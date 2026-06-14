"""Heldout command-line interface."""

from __future__ import annotations

import sys
from pathlib import Path

import typer

from heldout import __version__, scaffold
from heldout.adapters import build_adapter
from heldout.config import Config, ConfigError, load_config
from heldout.dataset import load_dataset
from heldout.engine import RunResult, run_eval
from heldout.gate import evaluate_gate
from heldout.graders import build_grader
from heldout.perturbations import build_perturbations
from heldout.report import render
from heldout.store import Store

app = typer.Typer(
    add_completion=False,
    help="Heldout: the fair exam for AI agents. Tells you if your agent generalized "
    "or just memorized its test cases.",
)


def _err(msg: str) -> None:
    typer.secho(msg, fg=typer.colors.RED, err=True)
    raise typer.Exit(code=2)


def _execute(cfg: Config, *, perturb: bool, workers: int | None) -> RunResult:
    dataset = load_dataset(cfg.dataset.paths)
    adapter = build_adapter(cfg.adapter)
    grader = build_grader(cfg.grader)
    perts = build_perturbations(cfg.perturbations) if perturb else []
    return run_eval(
        dataset,
        adapter,
        grader,
        seed=cfg.split.seed,
        holdout_fraction=cfg.split.holdout,
        thresholds=cfg.thresholds.to_thresholds(),
        perturbations=perts,
        workers=workers or cfg.run.workers,
        adapter_name=cfg.adapter.get("type", ""),
        grader_name=cfg.grader.get("type", ""),
    )


@app.command()
def version() -> None:
    """Print the Heldout version."""
    typer.echo(__version__)


@app.command()
def init(directory: str = typer.Argument(".", help="Where to scaffold.")) -> None:
    """Scaffold a holdout.yaml, an example dataset, and an example agent."""
    base = Path(directory)
    (base / "cases").mkdir(parents=True, exist_ok=True)
    cfg = base / "holdout.yaml"
    if cfg.exists():
        _err(f"{cfg} already exists; refusing to overwrite.")
    cfg.write_text(scaffold.CONFIG_TEMPLATE)
    (base / "cases" / "example.yaml").write_text(scaffold.EXAMPLE_CASES)
    (base / "my_agent.py").write_text(scaffold.EXAMPLE_AGENT)
    typer.secho("Scaffolded Heldout project:", fg=typer.colors.GREEN)
    for f in ("holdout.yaml", "cases/example.yaml", "my_agent.py"):
        typer.echo(f"  {base / f}")
    typer.echo("\nNext: `holdout run`")


@app.command()
def run(
    config: str = typer.Option("holdout.yaml", "--config", "-c"),
    perturb: bool = typer.Option(True, "--perturb/--no-perturb"),
    workers: int = typer.Option(None, "--workers", "-w"),
    report: str = typer.Option("table", "--report", "-r", help="table | md | json"),
    record: bool = typer.Option(True, "--record/--no-record", help="Save run to history."),
) -> None:
    """Run the eval and print the report."""
    try:
        cfg = load_config(config)
        result = _execute(cfg, perturb=perturb, workers=workers)
    except (ConfigError, Exception) as e:  # noqa: BLE001
        _err(f"Error: {e}")
    typer.echo(render(result, report))
    if record:
        store = Store(cfg.storage.db_path)
        rid = store.record(result)
        store.close()
        if report == "table":
            typer.secho(f"\nRecorded as run #{rid}.", fg=typer.colors.BLUE)


@app.command()
def gate(
    config: str = typer.Option("holdout.yaml", "--config", "-c"),
    perturb: bool = typer.Option(True, "--perturb/--no-perturb"),
    report: str = typer.Option("table", "--report", "-r"),
) -> None:
    """Run the eval and fail (nonzero exit) if it regresses or overfits. For CI."""
    try:
        cfg = load_config(config)
        result = _execute(cfg, perturb=perturb, workers=None)
    except (ConfigError, Exception) as e:  # noqa: BLE001
        _err(f"Error: {e}")
    store = Store(cfg.storage.db_path)
    baseline = store.last_baseline()
    store.record(result)
    store.close()
    g = evaluate_gate(result, baseline)
    typer.echo(render(result, report))
    if g.passed:
        typer.secho("\nGATE PASSED", fg=typer.colors.GREEN)
    else:
        typer.secho("\nGATE FAILED", fg=typer.colors.RED)
        for r in g.reasons:
            typer.secho(f"  - {r}", fg=typer.colors.RED)
    raise typer.Exit(code=g.exit_code)


baseline_app = typer.Typer(help="Manage the baseline used by the gate.")
app.add_typer(baseline_app, name="baseline")


@baseline_app.command("set")
def baseline_set(
    run_id: int = typer.Argument(..., help="Run id to bless as baseline."),
    config: str = typer.Option("holdout.yaml", "--config", "-c"),
) -> None:
    """Mark a stored run as the baseline."""
    cfg = load_config(config)
    store = Store(cfg.storage.db_path)
    try:
        store.set_baseline(run_id)
        typer.secho(f"Run #{run_id} is now the baseline.", fg=typer.colors.GREEN)
    except ValueError as e:
        _err(str(e))
    finally:
        store.close()


@baseline_app.command("show")
def baseline_show(config: str = typer.Option("holdout.yaml", "--config", "-c")) -> None:
    """Show the current baseline."""
    cfg = load_config(config)
    store = Store(cfg.storage.db_path)
    b = store.last_baseline()
    store.close()
    if b is None:
        typer.echo("No baseline set.")
    else:
        typer.echo(f"#{b.id}  holdout={b.score_holdout:.2f}  verdict={b.verdict}  ({b.ts})")


@app.command()
def history(
    n: int = typer.Option(10, "--n"),
    config: str = typer.Option("holdout.yaml", "--config", "-c"),
) -> None:
    """Show recent runs."""
    cfg = load_config(config)
    store = Store(cfg.storage.db_path)
    rows = store.history(n)
    store.close()
    if not rows:
        typer.echo("No runs yet.")
        return
    typer.echo(f"{'id':>4}  {'seen':>6}  {'holdout':>7}  {'gap':>6}  verdict")
    for r in rows:
        star = "*" if r.is_baseline else " "
        typer.echo(
            f"{star}{r.id:>3}  {r.score_seen:>6.2f}  {r.score_holdout:>7.2f}  "
            f"{r.overfit_gap:>+6.2f}  {r.verdict}"
        )


@app.command("judge-calibrate")
def judge_calibrate(
    labeled: str = typer.Option(..., "--labeled", help="Path to a human-labeled YAML/JSON set."),
    config: str = typer.Option("holdout.yaml", "--config", "-c"),
) -> None:
    """Measure how often the configured LLM judge agrees with human labels.

    The labeled file is a list of items, each with `input`, `output`, a human
    `label` (true/false or pass/fail), and optional `id`/`expect`. The grader in
    your config must be `type: llm_judge`.
    """
    import json as _json
    from pathlib import Path as _Path

    import yaml as _yaml

    from heldout.graders.llm_judge import LlmJudgeGrader, calibrate

    cfg = load_config(config)
    if cfg.grader.get("type") != "llm_judge":
        _err("judge-calibrate requires grader.type: llm_judge in your config.")
    grader = build_grader(cfg.grader)
    if not isinstance(grader, LlmJudgeGrader):  # pragma: no cover - defensive
        _err("Configured grader is not an LLM judge.")

    p = _Path(labeled)
    if not p.exists():
        _err(f"Labeled set not found: {p}")
    text = p.read_text()
    items = _yaml.safe_load(text) if p.suffix in {".yaml", ".yml"} else _json.loads(text)
    if not isinstance(items, list):
        _err(f"{p}: expected a list of labeled items.")

    try:
        rep = calibrate(grader, items)
    except Exception as e:  # noqa: BLE001
        _err(f"Calibration failed: {e}")

    typer.echo(f"Calibrated judge on {rep.n} labeled items:")
    typer.echo(f"  raw agreement   {rep.agreement:.2%}")
    typer.echo(f"  Cohen's kappa   {rep.kappa:+.3f}")
    typer.echo(f"  judge pass rate {rep.judge_pass_rate:.2%}   human {rep.human_pass_rate:.2%}")
    if rep.disagreements:
        typer.echo(f"  disagreements ({len(rep.disagreements)}):")
        for cid, h, j in rep.disagreements[:10]:
            typer.echo(
                f"    {cid}: human={'pass' if h else 'fail'} judge={'pass' if j else 'fail'}"
            )
    if rep.trustworthy:
        typer.secho("\nJudge looks trustworthy on this set.", fg=typer.colors.GREEN)
    else:
        typer.secho(
            "\nWARNING: low judge agreement. Do NOT trust this judge's verdicts as-is — "
            "tighten the rubric, switch models, or grade these tasks another way.",
            fg=typer.colors.RED,
        )


def main() -> None:
    app()


if __name__ == "__main__":
    sys.exit(main())
