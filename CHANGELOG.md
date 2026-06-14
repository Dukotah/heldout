# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-06-14

The first release: a working CLI that turns "my tests are green" into an honest
answer about whether an agent generalized.

### Added
- **Core eval loop** — deterministic seen/holdout split, adapters
  (callable, shell), and an engine that runs and grades each split in parallel.
- **Graders** — exact, contains, regex, numeric, JSON (exact + subset modes),
  callable, and an optional LLM judge (`pip install "heldout[judge]"`) with a
  provider-agnostic client and an Anthropic default.
- **`heldout judge-calibrate`** — measures judge/human agreement (raw + Cohen's
  kappa) and warns loudly when a judge can't be trusted.
- **Perturbations** — irrelevant context, whitespace, reorder, and synonyms;
  all label-preserving with skip-on-unsafe.
- **Metrics & verdict** — overfit gap, perturbation drop, and a
  generalized / likely_overfit / brittle / inconclusive verdict.
- **Memory & gate** — SQLite run history, baselines, and `heldout gate` for CI
  with correct exit codes and a markdown summary.
- **Reports** — terminal table, JSON, and markdown renderers.
- **GitHub Action** — composite action that runs the eval, comments the report
  on the PR, and fails the job on a bad gate.
- **Docs & examples** — quickstart, concepts, and recipes; a bundled toy agent
  (with an overfit twin) and a calculator example.

[Unreleased]: https://github.com/copperbaytech/heldout/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/copperbaytech/heldout/releases/tag/v0.1.0
