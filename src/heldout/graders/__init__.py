"""Graders: how Heldout scores an agent's output against a case."""

from __future__ import annotations

import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from heldout.dataset import Case


@dataclass
class GradeResult:
    passed: bool
    score: float
    reason: str


class GraderError(Exception):
    """Raised when a grader is misconfigured."""


class Grader(ABC):
    @abstractmethod
    def grade(self, case: Case, output: str) -> GradeResult: ...


def _norm(s: str) -> str:
    return " ".join(str(s).strip().split())


class ExactGrader(Grader):
    def grade(self, case: Case, output: str) -> GradeResult:
        want, got = _norm(case.expect), _norm(output)
        ok = want == got
        return GradeResult(ok, 1.0 if ok else 0.0, "exact match" if ok else f"expected '{want}'")


class ContainsGrader(Grader):
    def grade(self, case: Case, output: str) -> GradeResult:
        expected = case.expect if isinstance(case.expect, list) else [case.expect]
        missing = [e for e in expected if str(e) not in output]
        ok = not missing
        return GradeResult(ok, 1.0 if ok else 0.0, "contains all" if ok else f"missing {missing}")


class RegexGrader(Grader):
    def grade(self, case: Case, output: str) -> GradeResult:
        ok = re.search(str(case.expect), output) is not None
        return GradeResult(ok, 1.0 if ok else 0.0, "regex matched" if ok else "regex no match")


class NumericGrader(Grader):
    def __init__(self, tolerance: float = 1e-6) -> None:
        self._tol = tolerance

    def grade(self, case: Case, output: str) -> GradeResult:
        match = re.search(r"-?\d+(?:\.\d+)?", output)
        if not match:
            return GradeResult(False, 0.0, "no number found in output")
        got = float(match.group())
        want = float(case.expect)
        ok = abs(got - want) <= self._tol
        return GradeResult(ok, 1.0 if ok else 0.0, f"{got} vs {want}")


def build_grader(spec: dict[str, Any]) -> Grader:
    kind = spec.get("type", "exact")
    if kind == "exact":
        return ExactGrader()
    if kind == "contains":
        return ContainsGrader()
    if kind == "regex":
        return RegexGrader()
    if kind == "numeric":
        return NumericGrader(spec.get("tolerance", 1e-6))
    if kind == "json":
        from heldout.graders.extra import JsonGrader

        return JsonGrader(subset=spec.get("subset", False))
    if kind == "callable":
        from heldout.graders.extra import CallableGrader

        return CallableGrader(spec["target"])
    if kind == "llm_judge":
        from heldout.graders.llm_judge import DEFAULT_JUDGE_MODEL, LlmJudgeGrader

        return LlmJudgeGrader(
            spec.get("rubric", ""),
            model=spec.get("model", DEFAULT_JUDGE_MODEL),
            temperature=spec.get("temperature", 0.0),
        )
    raise GraderError(f"Unknown grader type: {kind!r}")
