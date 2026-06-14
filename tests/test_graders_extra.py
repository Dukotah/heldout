"""Tests for the extra graders (JSON, callable) and the synonyms perturbation."""

import pytest

from heldout.dataset import Case
from heldout.graders import GraderError, GradeResult, build_grader
from heldout.graders.extra import CallableGrader, JsonGrader
from heldout.perturbations import build_perturbations
from heldout.perturbations.synonyms import Synonyms


def _case(expect=None, input_="reverse: hello"):
    return Case(id="c1", input=input_, expect=expect)


# --- JsonGrader ------------------------------------------------------------


def test_json_exact_match():
    g = JsonGrader()
    assert g.grade(_case(expect={"a": 1, "b": 2}), '{"a": 1, "b": 2}').passed
    assert not g.grade(_case(expect={"a": 1}), '{"a": 2}').passed


def test_json_exact_rejects_extra_keys():
    g = JsonGrader(subset=False)
    assert not g.grade(_case(expect={"a": 1}), '{"a": 1, "b": 2}').passed


def test_json_subset_allows_extra_keys():
    g = JsonGrader(subset=True)
    assert g.grade(_case(expect={"a": 1}), '{"a": 1, "b": 2}').passed


def test_json_subset_nested():
    g = JsonGrader(subset=True)
    out = '{"user": {"name": "sam", "age": 3}, "extra": true}'
    assert g.grade(_case(expect={"user": {"name": "sam"}}), out).passed
    assert not g.grade(_case(expect={"user": {"name": "alex"}}), out).passed


def test_json_invalid_output_is_failure_not_crash():
    g = JsonGrader()
    r = g.grade(_case(expect={"a": 1}), "not json at all")
    assert r.passed is False
    assert "not valid JSON" in r.reason


def test_json_expectation_as_json_string():
    # expect given as a JSON string is parsed too.
    g = JsonGrader()
    assert g.grade(_case(expect='{"a": 1}'), '{"a": 1}').passed


def test_build_grader_json():
    assert isinstance(build_grader({"type": "json", "subset": True}), JsonGrader)


# --- CallableGrader --------------------------------------------------------


def _bool_grader(case, output):
    return output == "olleh"


def _tuple_grader(case, output):
    return (output == "olleh", 1.0 if output == "olleh" else 0.0, "checked")


def _result_grader(case, output):
    return GradeResult(True, 0.5, "partial")


def _bad_grader(case, output):
    return object()


def test_callable_grader_bool():
    g = CallableGrader(f"{__name__}:_bool_grader")
    assert g.grade(_case(), "olleh").passed
    assert not g.grade(_case(), "wrong").passed


def test_callable_grader_tuple_and_result():
    assert CallableGrader(f"{__name__}:_tuple_grader").grade(_case(), "olleh").reason == "checked"
    r = CallableGrader(f"{__name__}:_result_grader").grade(_case(), "x")
    assert r.score == 0.5


def test_callable_grader_bad_target():
    with pytest.raises(GraderError):
        CallableGrader("nope_no_colon")
    with pytest.raises(GraderError):
        CallableGrader(f"{__name__}:does_not_exist")


def test_callable_grader_bad_return_type():
    g = CallableGrader(f"{__name__}:_bad_grader")
    with pytest.raises(GraderError):
        g.grade(_case(), "x")


def test_build_grader_callable():
    g = build_grader({"type": "callable", "target": f"{__name__}:_bool_grader"})
    assert isinstance(g, CallableGrader)


# --- Synonyms perturbation -------------------------------------------------


def test_synonyms_swaps_known_verb_and_preserves_label():
    case = Case(id="rev-1", input="reverse: hello", expect="olleh")
    out = Synonyms().apply(case)
    assert out is not None
    assert "flip" in out.input.lower()
    assert "reverse" not in out.input.lower()
    assert out.expect == "olleh"  # label preserved
    assert out.id == "rev-1::synonyms"


def test_synonyms_is_case_insensitive():
    out = Synonyms().apply(Case(id="c", input="Compute 2 + 2", expect="4"))
    assert out is not None
    assert "calculate" in out.input.lower()


def test_synonyms_skips_when_no_known_synonym():
    # No curated synonym present -> skip (None), never corrupt.
    assert Synonyms().apply(Case(id="c", input="echo this back", expect="this back")) is None


def test_synonyms_registered():
    perts = build_perturbations(["synonyms"])
    assert len(perts) == 1
    assert perts[0].name == "synonyms"
