"""CI gate: compare a run to thresholds and the baseline, return an exit code."""

from __future__ import annotations

from dataclasses import dataclass, field

from heldout.engine import RunResult
from heldout.store import RunRow


@dataclass
class GateResult:
    passed: bool
    reasons: list[str] = field(default_factory=list)

    @property
    def exit_code(self) -> int:
        return 0 if self.passed else 1


def evaluate_gate(run: RunResult, baseline: RunRow | None = None) -> GateResult:
    """Fail on overfit, brittleness, or regression vs baseline."""
    m = run.metrics
    t = run.thresholds
    reasons: list[str] = []

    if m.n_holdout < t.min_holdout_cases:
        reasons.append(f"Inconclusive: only {m.n_holdout} holdout cases (< {t.min_holdout_cases}).")
        return GateResult(False, reasons)

    if m.overfit_gap > t.overfit_gap:
        reasons.append(
            f"Overfit gap {m.overfit_gap:.2f} exceeds threshold {t.overfit_gap:.2f} "
            f"(seen {m.score_seen:.2f} vs holdout {m.score_holdout:.2f})."
        )
    if m.perturbation_drop is not None and m.perturbation_drop > t.brittleness:
        reasons.append(
            f"Brittleness {m.perturbation_drop:.2f} exceeds threshold {t.brittleness:.2f}."
        )
    if baseline is not None:
        drop = round(baseline.score_holdout - m.score_holdout, 4)
        if drop > t.regression_tolerance:
            reasons.append(
                f"Regression: holdout score dropped {drop:.2f} vs baseline "
                f"({baseline.score_holdout:.2f} -> {m.score_holdout:.2f}), "
                f"tolerance {t.regression_tolerance:.2f}."
            )

    return GateResult(not reasons, reasons)
