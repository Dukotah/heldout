"""The eval engine: run the agent over splits, grade, and compute metrics."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from holdout.adapters import Adapter, AdapterError
from holdout.dataset import Case, Dataset
from holdout.graders import Grader
from holdout.metrics import Metrics, Thresholds, verdict
from holdout.perturbations import Perturbation, perturb_cases
from holdout.split import split


@dataclass
class CaseResult:
    case_id: str
    split: str  # seen | holdout | perturbed
    passed: bool
    score: float
    output: str
    reason: str
    perturbation: str | None = None


@dataclass
class RunResult:
    metrics: Metrics
    verdict: str
    results: list[CaseResult]
    seed: int
    dataset_hash: str
    thresholds: Thresholds
    adapter_name: str = ""
    grader_name: str = ""
    failures: list[CaseResult] = field(init=False)

    def __post_init__(self) -> None:
        self.failures = [r for r in self.results if not r.passed]


def _run_one(
    adapter: Adapter, grader: Grader, case: Case, split_name: str, perturbation: str | None = None
) -> CaseResult:
    try:
        output = adapter.run(case.input, case.metadata)
    except (AdapterError, Exception) as e:  # noqa: BLE001
        return CaseResult(case.id, split_name, False, 0.0, "", f"agent error: {e}", perturbation)
    g = grader.grade(case, output)
    return CaseResult(case.id, split_name, g.passed, g.score, output, g.reason, perturbation)


def _grade_split(
    adapter: Adapter, grader: Grader, items: list[tuple[Case, str, str | None]], workers: int
) -> list[CaseResult]:
    if workers <= 1:
        return [_run_one(adapter, grader, c, s, p) for c, s, p in items]
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(_run_one, adapter, grader, c, s, p) for c, s, p in items]
        return [f.result() for f in futures]


def run_eval(
    dataset: Dataset,
    adapter: Adapter,
    grader: Grader,
    *,
    seed: int,
    holdout_fraction: float,
    thresholds: Thresholds,
    perturbations: list[Perturbation] | None = None,
    workers: int = 8,
    adapter_name: str = "",
    grader_name: str = "",
) -> RunResult:
    seen, holdout = split(dataset.cases(), seed, holdout_fraction, thresholds.min_holdout_cases)

    items: list[tuple[Case, str, str | None]] = []
    items += [(c, "seen", None) for c in seen]
    items += [(c, "holdout", None) for c in holdout]

    perturbed_pairs = perturb_cases(holdout, perturbations) if perturbations else []
    items += [(c, "perturbed", name) for c, name in perturbed_pairs]

    results = _grade_split(adapter, grader, items, workers)

    def mean(split_name: str) -> float:
        rs = [r.score for r in results if r.split == split_name]
        return round(sum(rs) / len(rs), 4) if rs else 0.0

    n_perturbed = sum(1 for r in results if r.split == "perturbed")
    metrics = Metrics(
        score_seen=mean("seen"),
        score_holdout=mean("holdout"),
        score_perturbed=mean("perturbed") if n_perturbed else None,
        n_seen=len(seen),
        n_holdout=len(holdout),
        n_perturbed=n_perturbed,
    )
    v = verdict(metrics, thresholds)
    return RunResult(
        metrics=metrics,
        verdict=v,
        results=results,
        seed=seed,
        dataset_hash=dataset.hash(),
        thresholds=thresholds,
        adapter_name=adapter_name,
        grader_name=grader_name,
    )
