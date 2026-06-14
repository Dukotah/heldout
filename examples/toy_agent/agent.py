"""Toy agents for demonstrating Holdout.

Tasks are simple, deterministic string operations:
    "add: 2 3"      -> "5"
    "reverse: abc"  -> "cba"
    "upper: abc"    -> "ABC"

`good_agent` actually solves the task, so it generalizes.

`overfit_agent` simulates a developer who tuned against the visible test set:
it loads the dataset, recomputes the SAME deterministic split Holdout uses, and
memorizes the answers to the SEEN cases only. On anything else (the holdout
split) it falls back to a wrong default. This produces a large overfit gap --
exactly the failure Holdout is designed to catch.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

_HERE = Path(__file__).parent


def _solve(text: str) -> str:
    op, _, arg = text.partition(":")
    op, arg = op.strip().lower(), arg.strip()
    if op == "add":
        a, b = (int(x) for x in arg.split())
        return str(a + b)
    if op == "reverse":
        return arg[::-1]
    if op == "upper":
        return arg.upper()
    return "?"


_KNOWN_OPS = {"add", "reverse", "upper"}


def good_agent(case_input: str, metadata: dict[str, Any]) -> str:
    # Robust to irrelevant surrounding context: act only on a line whose
    # operator we actually recognize, ignoring noise lines.
    for line in case_input.splitlines():
        op = line.partition(":")[0].strip().lower()
        if op in _KNOWN_OPS:
            return _solve(line)
    return _solve(case_input)


_MEMORY: dict[str, str] | None = None


def _build_memory() -> dict[str, str]:
    # The "leaked exam": memorize only the SEEN split's answers.
    from holdout.dataset import load_dataset
    from holdout.split import export_seen

    ds = load_dataset(["cases/*.yaml"], base_dir=_HERE)
    seen = export_seen(ds.cases(), seed=42, holdout_fraction=0.30)
    return {c.input: str(c.expect) for c in seen}


def overfit_agent(case_input: str, metadata: dict[str, Any]) -> str:
    global _MEMORY
    if _MEMORY is None:
        _MEMORY = _build_memory()
    # Strip any perturbation prefix the same way a memorizer would fail to.
    return _MEMORY.get(case_input, "WRONG")
