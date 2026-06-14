"""End-to-end: the toy agents must produce the expected verdicts.

This is the product's whole thesis as an executable test: the generalizing
agent passes, the memorizer is caught.
"""

import sys
from pathlib import Path

import pytest

TOY = Path(__file__).resolve().parents[1] / "examples" / "toy_agent"


@pytest.fixture
def in_toy(monkeypatch):
    monkeypatch.syspath_prepend(str(TOY))
    monkeypatch.chdir(TOY)
    # reset memo + import fresh
    for m in [k for k in list(sys.modules) if k == "agent"]:
        del sys.modules[m]
    yield


def _run(cfg_name):
    from holdout.cli import _execute
    from holdout.config import load_config

    cfg = load_config(cfg_name)
    return _execute(cfg, perturb=True, workers=1)


def test_good_agent_generalizes(in_toy):
    r = _run("holdout.yaml")
    assert r.verdict == "generalized"
    assert r.metrics.score_holdout > 0.9


def test_overfit_agent_is_caught(in_toy):
    r = _run("holdout.overfit.yaml")
    assert r.verdict == "likely_overfit"
    assert r.metrics.score_seen > 0.9
    assert r.metrics.score_holdout < 0.2
    assert r.metrics.overfit_gap > 0.5
