"""Perturbations: label-preserving input mutations to test robustness.

Rule: if a perturbation cannot guarantee the correct answer is preserved for a
given case, it must skip that case (return None) rather than corrupt it.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from heldout.dataset import Case


class Perturbation(ABC):
    name: str

    @abstractmethod
    def apply(self, case: Case) -> Case | None:
        """Return a mutated copy, or None to skip this case as unsafe."""


class IrrelevantContext(Perturbation):
    """Prepend benign, irrelevant text. Assumes the task answer is invariant
    to extra surrounding context."""

    name = "irrelevant_context"
    _PREFIX = "(Note: please ignore this sentence, it is not part of the task.)\n"

    def apply(self, case: Case) -> Case | None:
        return case.model_copy(
            update={"id": f"{case.id}::irrelevant_context", "input": self._PREFIX + case.input}
        )


class Whitespace(Perturbation):
    """Reformat whitespace without changing tokens."""

    name = "whitespace"

    def apply(self, case: Case) -> Case | None:
        mutated = "  ".join(case.input.split())
        if mutated == case.input:
            return None
        return case.model_copy(update={"id": f"{case.id}::whitespace", "input": mutated})


class Reorder(Perturbation):
    """Reorder data lines. Only safe when the case declares order-invariance,
    so it skips otherwise."""

    name = "reorder"

    def apply(self, case: Case) -> Case | None:
        if not case.metadata.get("order_invariant"):
            return None
        lines = case.input.splitlines()
        if len(lines) < 3:
            return None
        head, *rest = lines
        rest = list(reversed(rest))
        mutated = "\n".join([head, *rest])
        return case.model_copy(update={"id": f"{case.id}::reorder", "input": mutated})


from heldout.perturbations.synonyms import Synonyms  # noqa: E402

_REGISTRY: dict[str, type[Perturbation]] = {
    p.name: p for p in (IrrelevantContext, Whitespace, Reorder, Synonyms)
}


def build_perturbations(names: list[str]) -> list[Perturbation]:
    out: list[Perturbation] = []
    for n in names:
        if n not in _REGISTRY:
            raise ValueError(f"Unknown perturbation: {n!r}. Known: {sorted(_REGISTRY)}")
        out.append(_REGISTRY[n]())
    return out


def perturb_cases(cases: list[Case], perts: list[Perturbation]) -> list[tuple[Case, str]]:
    """Apply each perturbation to each case, skipping unsafe ones.

    Returns (mutated_case, perturbation_name); the expected answer is carried
    through unchanged so the original grader still applies.
    """
    out: list[tuple[Case, str]] = []
    for c in cases:
        for p in perts:
            mutated = p.apply(c)
            if mutated is not None:
                out.append((mutated, p.name))
    return out
