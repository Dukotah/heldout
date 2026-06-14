from heldout.dataset import Case
from heldout.graders import ContainsGrader, ExactGrader, NumericGrader, RegexGrader


def c(expect):
    return Case(id="x", input="i", expect=expect)


def test_exact():
    assert ExactGrader().grade(c("5"), " 5 ").passed
    assert not ExactGrader().grade(c("5"), "6").passed


def test_contains():
    assert ContainsGrader().grade(c(["a", "b"]), "xax b y").passed
    assert not ContainsGrader().grade(c(["a", "z"]), "a only").passed


def test_regex():
    assert RegexGrader().grade(c(r"\d+"), "abc 42").passed


def test_numeric():
    assert NumericGrader().grade(c(5), "the answer is 5").passed
    assert NumericGrader(tolerance=0.1).grade(c(5), "5.05").passed
    assert not NumericGrader().grade(c(5), "no number").passed
