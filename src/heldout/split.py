"""Deterministic holdout splitter.

A case is always assigned to the same split for a given (id, seed). This makes
runs reproducible and CI gates stable.
"""

from __future__ import annotations

import hashlib
import warnings

from heldout.dataset import Case

_BUCKETS = 10_000


def _bucket(case_id: str, seed: int) -> int:
    digest = hashlib.sha256(f"{case_id}:{seed}".encode()).hexdigest()
    return int(digest, 16) % _BUCKETS


def is_holdout(case_id: str, seed: int, holdout_fraction: float) -> bool:
    """Return True if this case belongs to the holdout split."""
    return _bucket(case_id, seed) < int(holdout_fraction * _BUCKETS)


def split(
    cases: list[Case], seed: int, holdout_fraction: float, min_holdout: int = 5
) -> tuple[list[Case], list[Case]]:
    """Split cases into (seen, holdout) deterministically."""
    if not 0.0 < holdout_fraction < 1.0:
        raise ValueError("holdout_fraction must be between 0 and 1 (exclusive).")
    seen: list[Case] = []
    holdout: list[Case] = []
    for c in cases:
        (holdout if is_holdout(c.id, seed, holdout_fraction) else seen).append(c)
    if len(holdout) < min_holdout:
        warnings.warn(
            f"holdout split has only {len(holdout)} cases (< {min_holdout}); "
            "results may be inconclusive. Add more cases or raise the holdout fraction.",
            stacklevel=2,
        )
    return seen, holdout


def export_seen(cases: list[Case], seed: int, holdout_fraction: float) -> list[Case]:
    """Return only the seen split (for the developer to tune against)."""
    seen, _ = split(cases, seed, holdout_fraction, min_holdout=0)
    return seen
