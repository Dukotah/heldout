from heldout.dataset import Case
from heldout.perturbations import IrrelevantContext, Reorder, Whitespace


def test_irrelevant_context_preserves_expect():
    c = Case(id="x", input="reverse: abc", expect="cba")
    out = IrrelevantContext().apply(c)
    assert out is not None
    assert out.expect == "cba"
    assert "reverse: abc" in out.input


def test_whitespace_skips_when_noop():
    assert Whitespace().apply(Case(id="x", input="oneword", expect="x")) is None


def test_reorder_skips_unless_declared_safe():
    unsafe = Case(id="x", input="a\nb\nc\nd", expect="x")
    assert Reorder().apply(unsafe) is None
    safe = Case(id="y", input="head\nb\nc\nd", expect="x", metadata={"order_invariant": True})
    assert Reorder().apply(safe) is not None
