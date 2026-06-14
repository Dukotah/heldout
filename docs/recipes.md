# Recipes

Copy-paste setups for common situations.

## Grade with an exact / contains / regex / numeric match

```yaml
grader:
  type: exact        # normalized exact string match
# type: contains     # output must contain the expected substring(s)
# type: regex        # output must match the expected pattern
# type: numeric      # parse a number from the output, compare within tolerance
#   tolerance: 0.01
```

## Call any agent, in any language (shell adapter)

The shell adapter passes the case input on **stdin** and reads the agent's
answer from **stdout**. Anything that reads stdin and prints stdout works.

```yaml
adapter:
  type: shell
  command: "node agent.js"
run:
  workers: 8
  timeout_seconds: 60
```

A crash or timeout is recorded as a failed case — it never takes down the run.

## Call a Python function directly (callable adapter)

```yaml
adapter:
  type: callable
  target: "my_module:solve"   # def solve(case_input: str, metadata: dict) -> str
```

## Grade open-ended outputs with an LLM judge

Install the extra (`pip install "heldout[judge]"`) and set `ANTHROPIC_API_KEY`.

```yaml
grader:
  type: llm_judge
  rubric: "Pass if the answer correctly and completely resolves the task."
  model: "claude-haiku-4-5-20251001"   # cheap by default; override as needed
  temperature: 0.0
```

**Always calibrate a judge before you trust it.** Build a small set of items
you've labeled by hand and check agreement:

```yaml
# labeled.yaml
- id: ex1
  input: "Summarize: the cat sat on the mat"
  output: "A cat sat on a mat."
  label: pass
- id: ex2
  input: "Summarize: the cat sat on the mat"
  output: "Dogs are great."
  label: fail
```

```bash
heldout judge-calibrate --labeled labeled.yaml
```

It reports raw agreement and Cohen's kappa and warns loudly if the judge
disagrees with you too often — an uncalibrated judge is a lie generator.

## Gate a regression in CI (GitHub Actions)

```yaml
# .github/workflows/heldout.yml
name: heldout
on: [pull_request]
jobs:
  exam:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install heldout
      - run: heldout run --report md
      - run: heldout gate        # nonzero exit fails the job
```

Commit a baseline run's database (or set the baseline in a prior step) so the
gate has something to compare against.

## Tune the thresholds

```yaml
thresholds:
  overfit_gap: 0.15          # fail if seen − holdout exceeds this
  brittleness: 0.20          # fail if holdout − perturbed exceeds this
  regression_tolerance: 0.05 # fail if holdout drops more than this vs baseline
  min_holdout_cases: 5       # below this, the verdict is "inconclusive"
```

## Reproduce a run exactly

Same `seed` + same dataset + same code = same split and same report. To change
which cases are held out without changing anything else, change the `seed`.
