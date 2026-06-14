from heldout.dataset import Case
from heldout.split import is_holdout, split


def _cases(n):
    return [Case(id=f"c{i}", input=f"in{i}", expect=str(i)) for i in range(n)]


def test_split_is_deterministic():
    cases = _cases(100)
    a = split(cases, seed=42, holdout_fraction=0.3, min_holdout=0)
    b = split(cases, seed=42, holdout_fraction=0.3, min_holdout=0)
    assert [c.id for c in a[0]] == [c.id for c in b[0]]
    assert [c.id for c in a[1]] == [c.id for c in b[1]]


def test_split_changes_with_seed():
    cases = _cases(200)
    h1 = {c.id for c in split(cases, 1, 0.3, 0)[1]}
    h2 = {c.id for c in split(cases, 2, 0.3, 0)[1]}
    assert h1 != h2


def test_fraction_roughly_holds():
    cases = _cases(1000)
    _, holdout = split(cases, 42, 0.3, 0)
    assert 0.25 < len(holdout) / 1000 < 0.35


def test_case_always_same_side():
    assert is_holdout("abc", 42, 0.3) == is_holdout("abc", 42, 0.3)
