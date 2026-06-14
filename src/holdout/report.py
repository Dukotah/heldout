"""Render run results as terminal text, markdown, or JSON."""

from __future__ import annotations

import json

from holdout.engine import RunResult
from holdout.metrics import VERDICT_BLURB

_VERDICT_TAG = {
    "generalized": "PASS  generalized",
    "likely_overfit": "FAIL  likely overfit",
    "brittle": "FAIL  brittle",
    "inconclusive": "????  inconclusive",
}


def _pct(x: float | None) -> str:
    return "  n/a" if x is None else f"{x * 100:5.1f}%"


def render_terminal(run: RunResult) -> str:
    m = run.metrics
    lines = []
    lines.append("=" * 56)
    lines.append("  HOLDOUT REPORT")
    lines.append("=" * 56)
    lines.append(f"  seen        {_pct(m.score_seen)}   ({m.n_seen} cases)")
    lines.append(f"  holdout     {_pct(m.score_holdout)}   ({m.n_holdout} cases)")
    if m.score_perturbed is not None:
        lines.append(f"  perturbed   {_pct(m.score_perturbed)}   ({m.n_perturbed} cases)")
    lines.append("-" * 56)
    lines.append(f"  overfit gap        {m.overfit_gap:+.2f}   (seen - holdout)")
    if m.perturbation_drop is not None:
        lines.append(f"  perturbation drop  {m.perturbation_drop:+.2f}   (holdout - perturbed)")
    lines.append("-" * 56)
    lines.append(f"  VERDICT: {_VERDICT_TAG.get(run.verdict, run.verdict)}")
    lines.append(f"  {VERDICT_BLURB.get(run.verdict, '')}")
    if run.failures:
        lines.append("-" * 56)
        lines.append(f"  top failing cases ({len(run.failures)} total):")
        for r in run.failures[:5]:
            tag = f"[{r.split}]"
            lines.append(f"    {tag:<12} {r.case_id}: {r.reason[:60]}")
    lines.append("=" * 56)
    return "\n".join(lines)


def render_markdown(run: RunResult) -> str:
    m = run.metrics
    out = ["## Holdout report", ""]
    out.append("| split | score | cases |")
    out.append("|---|---|---|")
    out.append(f"| seen | {_pct(m.score_seen)} | {m.n_seen} |")
    out.append(f"| holdout | {_pct(m.score_holdout)} | {m.n_holdout} |")
    if m.score_perturbed is not None:
        out.append(f"| perturbed | {_pct(m.score_perturbed)} | {m.n_perturbed} |")
    out.append("")
    out.append(f"**Overfit gap:** {m.overfit_gap:+.2f}  ")
    if m.perturbation_drop is not None:
        out.append(f"**Perturbation drop:** {m.perturbation_drop:+.2f}  ")
    out.append(f"**Verdict:** `{run.verdict}` — {VERDICT_BLURB.get(run.verdict, '')}")
    return "\n".join(out)


def render_json(run: RunResult) -> str:
    m = run.metrics
    payload = {
        "verdict": run.verdict,
        "seed": run.seed,
        "dataset_hash": run.dataset_hash,
        "metrics": {
            "score_seen": m.score_seen,
            "score_holdout": m.score_holdout,
            "score_perturbed": m.score_perturbed,
            "overfit_gap": m.overfit_gap,
            "perturbation_drop": m.perturbation_drop,
            "n_seen": m.n_seen,
            "n_holdout": m.n_holdout,
            "n_perturbed": m.n_perturbed,
        },
        "failures": [
            {"case_id": r.case_id, "split": r.split, "reason": r.reason} for r in run.failures
        ],
    }
    return json.dumps(payload, indent=2)


def render(run: RunResult, fmt: str) -> str:
    if fmt == "table":
        return render_terminal(run)
    if fmt == "md":
        return render_markdown(run)
    if fmt == "json":
        return render_json(run)
    raise ValueError(f"Unknown report format: {fmt}")
