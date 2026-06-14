"""LLM-judge grader (optional extra).

This grader asks a language model to score an agent's output against a rubric.
It is provider-agnostic: any object implementing :class:`JudgeClient` can drive
it. The default client calls the Anthropic Messages API, but the Anthropic SDK
is imported lazily so the core package never depends on it.

An LLM judge is only trustworthy if it agrees with humans. Ship
``heldout judge-calibrate`` (see :func:`calibrate`) alongside any judge use and
watch the agreement numbers.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from heldout.dataset import Case
from heldout.graders import Grader, GraderError, GradeResult

# Cheap, fast judge model. Confirmed against Anthropic's model list (Haiku 4.5).
# Override via the grader config's `model:` key.
DEFAULT_JUDGE_MODEL = "claude-haiku-4-5-20251001"

JUDGE_SYSTEM = (
    "You are a strict, fair grader for AI agent outputs. You are given a task, "
    "the agent's output, an optional reference answer, and a rubric. Decide "
    "whether the output satisfies the rubric. Respond with ONLY a single JSON "
    'object: {"passed": bool, "score": number between 0 and 1, "reason": string}. '
    "Do not include any prose outside the JSON."
)


class JudgeClient(ABC):
    """Minimal interface a judge backend must implement."""

    @abstractmethod
    def complete(self, *, system: str, user: str, model: str, temperature: float) -> str:
        """Return the model's text response to a single user message."""


class AnthropicJudgeClient(JudgeClient):
    """Default judge backend: the Anthropic Messages API.

    The Anthropic SDK is imported here, not at module load, so importing this
    module (or the core package) never requires the optional dependency.
    Authentication uses the ``ANTHROPIC_API_KEY`` environment variable unless an
    explicit key is passed.
    """

    def __init__(self, api_key: str | None = None, max_tokens: int = 1024) -> None:
        try:
            import anthropic
        except ImportError as e:  # pragma: no cover - exercised only without the extra
            raise GraderError(
                "The llm_judge grader needs the optional 'judge' extra. "
                "Install it with:  pip install 'heldout[judge]'"
            ) from e
        self._client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
        self._max_tokens = max_tokens

    def complete(self, *, system: str, user: str, model: str, temperature: float) -> str:
        msg = self._client.messages.create(
            model=model,
            max_tokens=self._max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(
            block.text for block in msg.content if getattr(block, "type", None) == "text"
        )


@dataclass
class _Verdict:
    passed: bool
    score: float
    reason: str


def _coerce_passed(obj: dict, score: float) -> bool:
    raw = obj.get("passed")
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)):
        return bool(raw)
    if isinstance(raw, str):
        return raw.strip().lower() in {"true", "yes", "pass", "passed", "1"}
    # No explicit pass flag: fall back to the score.
    return score >= 0.5


def parse_verdict(raw: str) -> _Verdict:
    """Parse a model response into a verdict, tolerating prose and code fences.

    Raises :class:`GraderError` if no JSON object with the expected shape is found.
    """
    text = raw.strip()
    obj: dict | None = None
    try:
        candidate = json.loads(text)
        if isinstance(candidate, dict):
            obj = candidate
    except (json.JSONDecodeError, ValueError):
        obj = None
    if obj is None:
        # Grab the first balanced-looking {...} block.
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                candidate = json.loads(match.group())
                if isinstance(candidate, dict):
                    obj = candidate
            except (json.JSONDecodeError, ValueError):
                obj = None
    if obj is None:
        raise GraderError(f"Judge returned no parseable JSON verdict: {raw[:200]!r}")

    try:
        score = float(obj.get("score", 0.0))
    except (TypeError, ValueError):
        score = 0.0
    score = max(0.0, min(1.0, score))
    passed = _coerce_passed(obj, score)
    reason = str(obj.get("reason", "")).strip() or "(no reason given)"
    return _Verdict(passed=passed, score=score, reason=reason)


def _build_user_prompt(rubric: str, case: Case, output: str) -> str:
    parts = [
        "TASK:",
        case.input,
        "",
        "AGENT OUTPUT:",
        output,
    ]
    if case.expect is not None:
        parts += ["", "REFERENCE ANSWER:", str(case.expect)]
    parts += ["", "RUBRIC:", rubric]
    return "\n".join(parts)


class LlmJudgeGrader(Grader):
    """Score outputs with an LLM against a rubric.

    Args:
        rubric: the human-readable pass criteria sent to the judge.
        client: a :class:`JudgeClient`; defaults to :class:`AnthropicJudgeClient`.
        model: model id for the default client (ignored if a custom client hard-codes one).
        temperature: sampling temperature; 0 for determinism-as-possible.
    """

    def __init__(
        self,
        rubric: str,
        *,
        client: JudgeClient | None = None,
        model: str = DEFAULT_JUDGE_MODEL,
        temperature: float = 0.0,
    ) -> None:
        if not rubric or not str(rubric).strip():
            raise GraderError("The llm_judge grader requires a non-empty 'rubric'.")
        self._rubric = str(rubric)
        self._model = model
        self._temperature = temperature
        # Defer constructing the default client (and importing anthropic) until needed.
        self._client = client
        self._client_factory = AnthropicJudgeClient

    def _get_client(self) -> JudgeClient:
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    def grade(self, case: Case, output: str) -> GradeResult:
        user = _build_user_prompt(self._rubric, case, output)
        try:
            raw = self._get_client().complete(
                system=JUDGE_SYSTEM,
                user=user,
                model=self._model,
                temperature=self._temperature,
            )
            verdict = parse_verdict(raw)
        except GraderError as e:
            # An unparseable or failed judgment is recorded as a non-pass with a
            # clear reason rather than crashing the whole run.
            return GradeResult(False, 0.0, f"judge error: {e}")
        return GradeResult(verdict.passed, verdict.score, verdict.reason)


# --- Calibration -----------------------------------------------------------


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Cohen's kappa for two binary raters. Returns 0.0 for degenerate inputs."""
    if not a or len(a) != len(b):
        return 0.0
    n = len(a)
    po = sum(1 for x, y in zip(a, b, strict=True) if x == y) / n
    pa_yes = sum(a) / n
    pb_yes = sum(b) / n
    pe = pa_yes * pb_yes + (1 - pa_yes) * (1 - pb_yes)
    if pe >= 1.0:
        # Perfect chance agreement (all one class on both sides): kappa undefined.
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1 - pe), 4)


@dataclass
class CalibrationReport:
    n: int
    agreement: float
    kappa: float
    judge_pass_rate: float
    human_pass_rate: float
    disagreements: list[tuple[str, bool, bool]] = field(default_factory=list)

    @property
    def trustworthy(self) -> bool:
        """A rough bar: high raw agreement and at least moderate kappa."""
        return self.agreement >= 0.8 and self.kappa >= 0.6


def _as_bool_label(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"true", "yes", "pass", "passed", "1"}
    raise GraderError(f"Cannot interpret human label {value!r} as pass/fail.")


def calibrate(grader: LlmJudgeGrader, items: list[dict]) -> CalibrationReport:
    """Run the judge over human-labeled items and measure agreement.

    Each item needs ``input``, ``output``, and a human ``label`` (bool or
    pass/fail string). ``id`` and ``expect`` are optional.
    """
    if not items:
        raise GraderError("Calibration set is empty.")
    human: list[bool] = []
    judge: list[bool] = []
    disagreements: list[tuple[str, bool, bool]] = []
    for i, item in enumerate(items):
        if "label" not in item:
            raise GraderError(f"Calibration item {i} is missing a human 'label'.")
        cid = str(item.get("id", i))
        case = Case(id=cid, input=str(item["input"]), expect=item.get("expect"))
        h = _as_bool_label(item["label"])
        j = grader.grade(case, str(item.get("output", ""))).passed
        human.append(h)
        judge.append(j)
        if h != j:
            disagreements.append((cid, h, j))
    n = len(items)
    agreement = round(sum(1 for h, j in zip(human, judge, strict=True) if h == j) / n, 4)
    return CalibrationReport(
        n=n,
        agreement=agreement,
        kappa=cohens_kappa(human, judge),
        judge_pass_rate=round(sum(judge) / n, 4),
        human_pass_rate=round(sum(human) / n, 4),
        disagreements=disagreements,
    )
