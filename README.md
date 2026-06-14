# Heldout

> **Your agent passed its tests. So did the student who saw the exam the night before.**

[![PyPI](https://img.shields.io/pypi/v/heldout.svg)](https://pypi.org/project/heldout/)
[![CI](https://github.com/copperbaytech/heldout/actions/workflows/ci.yml/badge.svg)](https://github.com/copperbaytech/heldout/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)

**The fair exam for AI agents.** Heldout tells you whether your agent actually *generalized* — or just *memorized the test cases you tuned it against*.

Most teams evaluate an agent on a handful of cases they also used while building it, watch them go green, and ship. That proves almost nothing: it's a student who saw the exam the night before. Heldout hides part of your cases (the **holdout** split), runs your agent on those plus harmless variations, and reports an **overfit gap** — the honest difference between "looks done" and "is done." Then it remembers your last good run and **gates CI** so a regression can't ship.

```
================================================
  HELDOUT REPORT
================================================
  seen         100.0%   (28 cases)
  holdout        8.3%   (12 cases)
------------------------------------------------
  overfit gap        +0.92   (seen - holdout)
------------------------------------------------
  VERDICT: FAIL  likely overfit
  The agent does much worse on held-out cases than seen ones —
  likely memorized, not learned.
================================================
```

That's Heldout catching an agent that aced its own test suite and would have face-planted in production.

## Install

```bash
pip install heldout
```

## Quickstart

```bash
heldout init          # scaffolds holdout.yaml, an example dataset, and an agent
heldout run           # runs the fair exam and prints the report
heldout gate          # same, but exits nonzero if it overfits or regresses (for CI)
```

Point Heldout at your agent by editing `holdout.yaml`:

```yaml
adapter:
  type: shell
  command: "python my_agent.py"   # reads input on stdin, prints output on stdout
dataset:
  paths: ["cases/*.yaml"]
grader:
  type: exact                      # exact | contains | regex | numeric
split:
  seed: 42
  holdout: 0.30
```

## Core ideas

- **seen** — the cases you're allowed to look at and tune against.
- **holdout** — cases withheld from you; the real exam. The split is deterministic (same seed → same split), so runs are reproducible and CI is stable.
- **overfit gap** = `score_seen − score_holdout`. High means memorized, not learned.
- **perturbation drop** = `score_holdout − score_perturbed`. High means brittle.
- **gate** — fails your build on overfit, brittleness, or a regression versus your blessed baseline.

## Try the catch yourself

```bash
cd examples/toy_agent
heldout run -c holdout.yaml           # a generalizing agent -> PASS
heldout run -c holdout.overfit.yaml   # an agent that "studied the seen split" -> caught
```

## Status

v0.1 — core eval loop, deterministic holdout split, perturbations, SQLite run history, and a CI gate. See `ROADMAP.md` for what's next (auto-generated cases, a GitHub Action, and a hosted tier).

## License

Apache-2.0.
