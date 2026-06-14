# Heldout GitHub Action

Run the [Heldout](https://github.com/copperbaytech/heldout) fair-exam eval in
CI: it runs the holdout eval, posts the markdown report as a PR comment, and
**fails the job** when your agent regresses, overfits, or turns brittle.

## Usage

```yaml
name: heldout
on: [pull_request]

jobs:
  exam:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      pull-requests: write   # needed to post the report comment
    steps:
      - uses: actions/checkout@v4
      - uses: copperbaytech/heldout/action@v0
        with:
          config: holdout.yaml
```

## Inputs

| Input | Default | Description |
|---|---|---|
| `config` | `holdout.yaml` | Path to the config, relative to `working-directory`. |
| `working-directory` | `.` | Directory to run from. **Dataset globs in the config resolve relative to this**, so point it at the folder that contains `cases/`. |
| `version` | `heldout` | What to `pip install`. A PyPI spec (`heldout`, `heldout==0.1.0`) or `.` to install from the checked-out repo. |
| `python-version` | `3.11` | Python version to set up. |
| `comment` | `true` | Post the markdown report as a PR comment. Skipped automatically when there is no PR. |
| `gate` | `true` | Run `heldout gate` and fail the job on a nonzero exit. |
| `github-token` | `${{ github.token }}` | Token used to post the comment. |

## Outputs

| Output | Description |
|---|---|
| `report` | Path to the generated `heldout-report.md`. |
| `passed` | `true`/`false` from the gate (empty if the gate was skipped). |

## Notes

- The report comment is **upserted** — re-running on the same PR updates the
  existing comment instead of stacking new ones (it's matched by a hidden
  `<!-- heldout-report -->` marker).
- The report is also written to the job summary (`$GITHUB_STEP_SUMMARY`), so you
  see it even on pushes with no PR.
- The comment is posted **before** the gate runs, so you still get the report
  when the gate fails the build. Posting a comment requires
  `permissions: pull-requests: write`.
- The gate compares against the baseline stored in your run database. Commit a
  blessed baseline (or set one in an earlier step) so the regression check has
  something to compare against; without a baseline it still checks overfitting
  and brittleness.

## Example

A complete, working workflow that runs the bundled toy agent lives at
[`.github/workflows/example-heldout.yml`](../.github/workflows/example-heldout.yml).
