"""Additional graders: structural JSON matching and user-defined callables.

These live in their own module (rather than the package __init__) so the core
grader surface stays small; they are wired into ``build_grader`` via the
registry.
"""

from __future__ import annotations

import importlib
import json
from collections.abc import Callable
from typing import Any

from heldout.dataset import Case
from heldout.graders import Grader, GraderError, GradeResult


def _as_data(value: Any) -> Any:
    """Return parsed JSON if ``value`` is a JSON string, else the value itself.

    Case expectations loaded from YAML are already Python objects; expectations
    written as a JSON string are parsed so both styles work.
    """
    if isinstance(value, str):
        try:
            return json.loads(value)
        except (json.JSONDecodeError, ValueError):
            return value
    return value


def _subset_match(want: Any, got: Any) -> bool:
    """True if ``want`` is structurally contained in ``got``.

    Dicts match when every key in ``want`` is present in ``got`` and its value
    subset-matches (recursively). Lists and scalars must be equal. This lets a
    case assert "these fields must be present and correct" while ignoring extra
    fields the agent also emitted.
    """
    if isinstance(want, dict):
        if not isinstance(got, dict):
            return False
        return all(k in got and _subset_match(v, got[k]) for k, v in want.items())
    return want == got


class JsonGrader(Grader):
    """Parse the output as JSON and compare it structurally to ``case.expect``.

    With ``subset=False`` (default) the parsed output must equal the expectation
    exactly. With ``subset=True`` the expectation only needs to be contained in
    the output (extra keys are allowed).
    """

    def __init__(self, subset: bool = False) -> None:
        self._subset = subset

    def grade(self, case: Case, output: str) -> GradeResult:
        try:
            got = json.loads(output)
        except (json.JSONDecodeError, ValueError) as e:
            return GradeResult(False, 0.0, f"output is not valid JSON: {e}")
        want = _as_data(case.expect)
        if self._subset:
            ok = _subset_match(want, got)
            reason = "expectation is a subset of output" if ok else "expected fields missing/wrong"
        else:
            ok = want == got
            reason = "json matches" if ok else f"expected {want!r}"
        return GradeResult(ok, 1.0 if ok else 0.0, reason)


def _resolve_callable(target: str) -> Callable[..., Any]:
    if ":" not in target:
        raise GraderError(f"CallableGrader target must be 'module:function', got {target!r}")
    mod_name, func_name = target.split(":", 1)
    try:
        module = importlib.import_module(mod_name)
        fn = getattr(module, func_name)
    except (ImportError, AttributeError) as e:
        raise GraderError(f"Could not import grader callable {target!r}: {e}") from e
    if not callable(fn):
        raise GraderError(f"Grader target {target!r} is not callable.")
    return fn


def _coerce_result(value: Any) -> GradeResult:
    """Accept a few convenient return shapes from a user grader function."""
    if isinstance(value, GradeResult):
        return value
    if isinstance(value, bool):
        return GradeResult(value, 1.0 if value else 0.0, "callable grader")
    if isinstance(value, (int, float)):
        score = float(value)
        return GradeResult(score >= 0.5, score, "callable grader")
    if isinstance(value, tuple) and len(value) == 3:
        passed, score, reason = value
        return GradeResult(bool(passed), float(score), str(reason))
    if isinstance(value, dict) and "passed" in value:
        return GradeResult(
            bool(value["passed"]),
            float(value.get("score", 1.0 if value["passed"] else 0.0)),
            str(value.get("reason", "callable grader")),
        )
    raise GraderError(
        "Callable grader must return a bool, a number, a (passed, score, reason) "
        f"tuple, a GradeResult, or a dict with 'passed'; got {type(value).__name__}."
    )


class CallableGrader(Grader):
    """Delegate scoring to a user-supplied ``module:function``.

    The function is called as ``fn(case, output)`` and may return a bool, a
    score in [0, 1], a ``(passed, score, reason)`` tuple, a ``GradeResult``, or a
    dict with a ``passed`` key.
    """

    def __init__(self, target: str) -> None:
        self._fn = _resolve_callable(target)

    def grade(self, case: Case, output: str) -> GradeResult:
        return _coerce_result(self._fn(case, output))
