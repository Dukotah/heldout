"""Synonym-swap perturbation.

Replaces instruction verbs with safe, meaning-preserving synonyms (e.g.
"reverse" -> "flip") so a robust agent that understood the task still answers
correctly. Only a curated, whole-word synonym map is used, and a case is skipped
(returns None) when no safe synonym applies — never guess and risk corrupting
the label.
"""

from __future__ import annotations

import re

from heldout.dataset import Case
from heldout.perturbations import Perturbation

# Curated, conservative synonyms that do not change the correct answer for the
# kinds of instruction verbs they replace. Keep this list strict: a synonym that
# could alter meaning does not belong here.
_SYNONYMS: dict[str, str] = {
    "reverse": "flip",
    "uppercase": "capitalize",
    "compute": "calculate",
    "add": "sum",
    "subtract": "deduct",
    "find": "determine",
    "summarize": "condense",
    "translate": "convert",
}


class Synonyms(Perturbation):
    """Swap one safe synonym in the instruction; skip if none apply."""

    name = "synonyms"

    def apply(self, case: Case) -> Case | None:
        text = case.input
        for word, replacement in _SYNONYMS.items():
            # Whole-word, case-insensitive; replace only the first occurrence so
            # the change is minimal and the answer stays invariant.
            pattern = re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE)
            new_text, count = pattern.subn(replacement, text, count=1)
            if count:
                return case.model_copy(update={"id": f"{case.id}::synonyms", "input": new_text})
        return None  # no safe synonym in this case — skip rather than corrupt it
