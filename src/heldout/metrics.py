"""Metrics and verdict logic."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Thresholds:
    overfit_gap: float = 0.15
    brittleness: float = 0.20
    regression_tolerance: float = 0.05
    min_holdout_cases: int = 5


@dataclass
class Metrics:
    score_seen: float
    score_holdout: float
    score_perturbed: float | None
    n_seen: int
    n_holdout: int
    n_perturbed: int
    overfit_gap: float = field(init=False)
    perturbation_drop: float | None = field(init=False)

    def __post_init__(self) -> None:
        self.overfit_gap = round(self.score_seen - self.score_holdout, 4)
        self.perturbation_drop = (
            None
            if self.score_perturbed is None
            else round(self.score_holdout - self.score_perturbed, 4)
        )


def verdict(m: Metrics, t: Thresholds) -> str:
    """Classify the run into a plain-language verdict."""
    if m.n_holdout < t.min_holdout_cases:
        return "inconclusive"
    if m.overfit_gap > t.overfit_gap:
        return "likely_overfit"
    if m.perturbation_drop is not None and m.perturbation_drop > t.brittleness:
        return "brittle"
    return "generalized"


VERDICT_BLURB = {
    "generalized": "The agent performs about as well on unseen cases — it generalized.",
    "likely_overfit": (
        "The agent does much worse on held-out cases than seen ones \u2014 "
        "likely memorized, not learned."
    ),
    "brittle": "The agent breaks under harmless input changes — not robust.",
    "inconclusive": "Too few holdout cases to judge. Add more cases or raise the holdout fraction.",
}
