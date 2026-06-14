# CLAUDE.md — Holdout

> This file is read automatically at the start of every Claude Code session. It is the source of truth for how this project is built. Follow it exactly. If a request conflicts with it, say so.

## What we are building

**Holdout** is an open-source tool that tells you whether an AI agent *actually generalized* or just *memorized its test cases*. It does this by hiding a portion of the eval cases from the developer ("holdout"), running the agent against those plus perturbed variants, and reporting an **overfit gap**. It also stores each run and **gates CI** so a regression can't ship.

One-liner: *the fair exam for AI agents.*

The full design is in `SPEC.md`. The phased plan is in `ROADMAP.md`. Read both before writing code in a new area.

## Non-negotiable working principles

1. **Test-driven.** For every new behavior: write a failing test first, then the minimal code to pass it. No feature lands without a test.
2. **Small, reviewable steps.** Prefer many small commits over one large one. If a change touches more than ~5 files or ~400 lines, stop and propose splitting it.
3. **The check gate.** `make check` (lint + type-check + tests) must pass before any task is considered done. Never report a task complete with a red check.
4. **Pure standard-library core where possible.** The core eval engine should have minimal dependencies so it installs anywhere. Heavy/optional features (LLM judge, HTML reports) go behind optional extras.
5. **Pluggable everything.** Adapters (how we call the agent), graders (how we score), and perturbations (how we stress inputs) are all interfaces with built-in implementations and a clean extension point. Never hard-code one agent or one model.
6. **Deterministic by default.** Same seed + same dataset + same code = same split and same report. Determinism is a feature; CI depends on it.
7. **Honest output.** The tool's entire value is telling users an uncomfortable truth. Never round away a regression or soften an overfit signal in the report.

## Tech stack (locked)

- **Language:** Python 3.11+
- **Package/deps manager:** `uv`
- **CLI framework:** Typer
- **Config validation:** Pydantic v2
- **Storage:** SQLite via the stdlib `sqlite3` (no ORM in core)
- **Testing:** pytest
- **Lint + format:** Ruff
- **Type checking:** Pyright (or mypy) in strict-ish mode
- **LLM judge (optional extra):** provider-agnostic; default adapter calls the Anthropic Messages API. Use a cheap model for judging (a Haiku-class model) and allow override. **Confirm current model IDs in Anthropic's docs — do not invent model strings.**
- **License:** Apache-2.0
- **Packaging:** `pyproject.toml`, publishable to PyPI. A GitHub Action wraps the CLI for CI.

## Repository layout (target)

```
holdout/
  pyproject.toml
  README.md
  LICENSE
  CLAUDE.md            # this file
  SPEC.md
  ROADMAP.md
  Makefile             # `make check`, `make test`, `make lint`, `make fmt`
  src/holdout/
    __init__.py
    cli.py             # Typer app
    config.py          # Pydantic config models + loader
    dataset.py         # case loading + validation
    split.py           # deterministic holdout splitter
    adapters/          # how we call the agent under test
    graders/           # how we score outputs
    perturbations/     # label-preserving input mutations
    engine.py          # orchestrates run -> score -> metrics
    metrics.py         # overfit gap, perturbation drop, pass rate
    store.py           # SQLite run history
    gate.py            # baseline comparison + CI exit codes
    report.py          # table / json / markdown / html renderers
  tests/
    ...
  examples/
    toy_agent/         # a tiny built-in agent + dataset for demos & dogfooding
  .github/workflows/   # our own CI
  action/              # the published GitHub Action (later phase)
```

## Definitions that must stay consistent across the codebase

- **case**: one eval item — `id`, `input`, `expect` (or grader-specific expectation), optional `tags`.
- **seen split**: cases the developer is allowed to look at and tune against.
- **holdout split**: cases withheld from the developer; the real test.
- **perturbed**: holdout cases mutated in a label-preserving way to test robustness.
- **score**: pass rate (0–1) on a split, per the configured grader.
- **overfit gap**: `score_seen - score_holdout`. High = memorized, didn't generalize.
- **perturbation drop**: `score_holdout - score_perturbed`. High = brittle.
- **baseline**: the last run blessed as "green," used by the gate to detect regressions.
- **gate**: a CI check that fails the build if holdout score dropped beyond tolerance or overfit gap exceeds the threshold.

## Conventions

- Public functions and CLI commands get docstrings and type hints.
- Errors are explicit and actionable; never swallow exceptions silently.
- Every CLI command has a `--help` that a new user can act on.
- Reports must be readable in a terminal first; rich/HTML is additive.
- Keep user-facing language plain. The audience is busy developers, not researchers.

## What NOT to do

- Don't add a web server, dashboard, or account system in Stage 1. (That's Phase 8.)
- Don't add heavyweight ML deps (torch, transformers) to the core.
- Don't build agent-specific integrations into core — they're adapters/examples.
- Don't make the LLM judge a hard dependency.
- Don't optimize prematurely; correctness and clarity first.

## Before you say a task is done, confirm

- [ ] New behavior has a test, and tests are green.
- [ ] `make check` passes (lint + types + tests).
- [ ] Public surfaces have docstrings and `--help` where relevant.
- [ ] The change is small enough to review in one sitting.
- [ ] You updated `README.md` if user-facing behavior changed.
