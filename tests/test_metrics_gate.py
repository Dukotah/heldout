from holdout.engine import RunResult
from holdout.gate import evaluate_gate
from holdout.metrics import Metrics, Thresholds, verdict
from holdout.store import RunRow


def mk(seen, hold, pert=None, n_hold=10):
    m = Metrics(
        seen, hold, pert, n_seen=20, n_holdout=n_hold, n_perturbed=0 if pert is None else 10
    )
    return RunResult(
        metrics=m,
        verdict=verdict(m, Thresholds()),
        results=[],
        seed=42,
        dataset_hash="h",
        thresholds=Thresholds(),
    )


def test_verdict_generalized():
    assert mk(0.9, 0.88).verdict == "generalized"


def test_verdict_overfit():
    assert mk(0.95, 0.5).verdict == "likely_overfit"


def test_verdict_brittle():
    assert mk(0.9, 0.88, pert=0.5).verdict == "brittle"


def test_verdict_inconclusive():
    assert mk(0.9, 0.9, n_hold=2).verdict == "inconclusive"


def test_gate_fails_on_overfit():
    g = evaluate_gate(mk(0.95, 0.5))
    assert not g.passed and g.exit_code == 1


def test_gate_passes_when_clean():
    assert evaluate_gate(mk(0.9, 0.88)).passed


def test_gate_fails_on_regression():
    baseline = RunRow(
        id=1,
        ts="t",
        score_seen=0.9,
        score_holdout=0.9,
        score_perturbed=None,
        overfit_gap=0.0,
        perturbation_drop=None,
        verdict="generalized",
        is_baseline=True,
    )
    g = evaluate_gate(mk(0.85, 0.7), baseline)
    assert not g.passed
    assert any("Regression" in r for r in g.reasons)
