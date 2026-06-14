# Contributing to Heldout

Thanks for helping build the fair exam for AI agents. Contributions of all
sizes are welcome — especially new graders and perturbations.

## Development setup

```bash
git clone https://github.com/copperbaytech/heldout
cd heldout
pip install -e ".[dev]"     # or: uv pip install -e ".[dev]"
```

Run the checks before you push:

```bash
make check     # ruff lint + format check + pytest
# or directly:
ruff check src tests && ruff format --check src tests && pytest -q
```

Sanity-check the demo end to end:

```bash
cd examples/toy_agent
heldout run -c holdout.yaml            # generalizes -> PASS
heldout run -c holdout.overfit.yaml    # memorizes  -> caught
```

## The bar for a change

This project lives or dies on trust in its output, so:

1. **Test-driven.** New behavior ships with a test. No feature lands without one.
2. **`make check` stays green.** Never open a PR with a red check.
3. **Small, reviewable PRs.** If a change touches more than ~5 files or ~400
   lines, split it.
4. **Determinism is sacred.** Same seed + same dataset + same code = same split
   and same report. Don't introduce nondeterminism into the core.
5. **Honest output.** Never round away a regression or soften an overfit signal.

See `CLAUDE.md` and `SPEC.md` for the full design and working principles.

## Adding a grader or perturbation

These are the easiest, highest-value contributions.

- **Grader:** add a `Grader` subclass (in `graders/` — a new module for anything
  non-trivial), register it in `build_grader`, and test exact/edge/invalid cases.
- **Perturbation:** add a `Perturbation` subclass in `perturbations/`, register
  it in the registry, and **honor the skip-on-unsafe rule** — if you can't
  guarantee the correct answer survives the mutation, return `None` for that
  case rather than corrupt it. Test both the swap and the skip.

## Commit and PR style

- Write clear commit messages describing the *why*, not just the *what*.
- Reference any related issue.
- Describe what you changed and how you verified it in the PR description.

## Reporting bugs and requesting features

Use the issue templates (bug report / feature request). For anything
security-sensitive, please open a private report rather than a public issue.

## License

By contributing, you agree your contributions are licensed under the project's
[Apache-2.0](LICENSE) license.
