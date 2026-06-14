"""Tests for the LLM-judge grader and calibration. No network: the client is mocked."""

import pytest

from heldout.dataset import Case
from heldout.graders import GraderError, build_grader
from heldout.graders.llm_judge import (
    LlmJudgeGrader,
    calibrate,
    cohens_kappa,
    parse_verdict,
)


class FakeClient:
    """A JudgeClient that returns a canned response and records its calls."""

    def __init__(self, response: str) -> None:
        self.response = response
        self.calls: list[dict] = []

    def complete(self, *, system: str, user: str, model: str, temperature: float) -> str:
        self.calls.append(
            {"system": system, "user": user, "model": model, "temperature": temperature}
        )
        return self.response


def _case(expect=None):
    return Case(id="c1", input="reverse 'ab'", expect=expect)


# --- verdict parsing -------------------------------------------------------


def test_parse_clean_json():
    v = parse_verdict('{"passed": true, "score": 1.0, "reason": "correct"}')
    assert v.passed is True
    assert v.score == 1.0
    assert v.reason == "correct"


def test_parse_json_with_surrounding_prose_and_fences():
    raw = 'Here is my verdict:\n```json\n{"passed": false, "score": 0.2, "reason": "wrong"}\n```'
    v = parse_verdict(raw)
    assert v.passed is False
    assert v.score == 0.2
    assert v.reason == "wrong"


def test_parse_clamps_score_and_derives_passed_from_score():
    v = parse_verdict('{"score": 5.0}')  # no "passed" key, score out of range
    assert v.score == 1.0  # clamped to [0, 1]
    assert v.passed is True  # derived from score >= 0.5


def test_parse_string_pass_flag():
    v = parse_verdict('{"passed": "yes", "score": 0.9, "reason": "ok"}')
    assert v.passed is True


def test_parse_unparseable_raises():
    with pytest.raises(GraderError):
        parse_verdict("the model rambled and produced no json at all")


# --- grader ----------------------------------------------------------------


def test_grader_passes_through_verdict_and_uses_temperature_zero():
    client = FakeClient('{"passed": true, "score": 1.0, "reason": "matches"}')
    grader = LlmJudgeGrader("Pass if reversed correctly.", client=client, model="m-test")
    result = grader.grade(_case(expect="ba"), "ba")
    assert result.passed is True
    assert result.score == 1.0
    assert client.calls[0]["temperature"] == 0.0
    assert client.calls[0]["model"] == "m-test"
    # The reference answer should be included in the prompt when present.
    assert "ba" in client.calls[0]["user"]
    assert "RUBRIC:" in client.calls[0]["user"]


def test_grader_records_unparseable_as_non_pass_without_crashing():
    client = FakeClient("no json here")
    grader = LlmJudgeGrader("rubric", client=client)
    result = grader.grade(_case(), "whatever")
    assert result.passed is False
    assert result.score == 0.0
    assert "judge error" in result.reason


def test_grader_requires_rubric():
    with pytest.raises(GraderError):
        LlmJudgeGrader("   ")


def test_build_grader_constructs_llm_judge_without_network():
    grader = build_grader({"type": "llm_judge", "rubric": "ok", "model": "m"})
    assert isinstance(grader, LlmJudgeGrader)


# --- calibration -----------------------------------------------------------


def test_cohens_kappa_perfect_and_chance():
    assert cohens_kappa([True, False, True], [True, False, True]) == 1.0
    # Total disagreement -> negative kappa.
    assert cohens_kappa([True, True], [False, False]) < 1.0


def test_calibrate_perfect_agreement():
    # Judge always says pass; all human labels are pass -> full agreement.
    grader = LlmJudgeGrader("r", client=FakeClient('{"passed": true, "score": 1, "reason": "x"}'))
    items = [
        {"id": "a", "input": "i", "output": "o", "label": True},
        {"id": "b", "input": "i", "output": "o", "label": "pass"},
    ]
    rep = calibrate(grader, items)
    assert rep.n == 2
    assert rep.agreement == 1.0
    assert rep.disagreements == []


def test_calibrate_flags_disagreement_and_is_not_trustworthy():
    # Judge always passes, but a human labeled one as fail -> disagreement.
    grader = LlmJudgeGrader("r", client=FakeClient('{"passed": true, "score": 1, "reason": "x"}'))
    items = [
        {"id": "a", "input": "i", "output": "o", "label": True},
        {"id": "b", "input": "i", "output": "o", "label": False},
    ]
    rep = calibrate(grader, items)
    assert rep.agreement == 0.5
    assert ("b", False, True) in rep.disagreements
    assert rep.trustworthy is False


def test_calibrate_requires_label():
    grader = LlmJudgeGrader("r", client=FakeClient('{"passed": true, "score": 1}'))
    with pytest.raises(GraderError):
        calibrate(grader, [{"input": "i", "output": "o"}])
