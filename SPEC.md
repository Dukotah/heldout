# SPEC.md — Holdout technical specification

This is the design Claude Code builds against. It is intentionally concrete. Where it says "interface," build an abstract base class plus at least one concrete implementation plus tests.

---

## 1. The problem, precisely

Developers building AI agents evaluate them on a small set of cases that they also used while building/tuning. Passing those cases proves little — it can't distinguish "the agent learned the task" from "the agent was tuned until these specific cases passed." Holdout makes that distinction measurable and turns it into a CI gate.

## 2. Core concepts and the data that flows

```
dataset (all cases)
        │  deterministic split (seed)
        ├──────────────► seen split        → developer tunes against this
        └──────────────► holdout split      → withheld; the real exam
                                │ perturb (label-preserving)
                                └──────────► perturbed set → robustness check

run = execute agent on (seen, holdout, perturbed) → grade each → metrics → report
store(run) → gate(run vs baseline) → CI pass/fail
```

## 3. Data model

### Case (input)
A case is loaded from YAML/JSON files.

```yaml
- id: csv-parse-001          # stable unique id (string)
  input: "Parse this CSV and return row count: a,b\n1,2\n3,4"
  expect: "2"                # interpretation depends on grader
  tags: [csv, easy]          # optional
  metadata: {}               # optional, passed through to adapter/grader
```

Rules:
- `id` must be unique across the dataset; it seeds the deterministic split (so a case is always on the same side of the split for a given seed).
- `expect` is grader-defined: a string for exact/contains, a number for numeric, an object for json-match, or a rubric for llm-judge.
- Validate with Pydantic; fail loudly on duplicate ids or malformed cases.

### Run record (stored)
SQLite row written after each `holdout run`.

```
runs(
  id INTEGER PK,
  ts TEXT,                 # ISO timestamp
  git_sha TEXT,            # current commit if available
  dataset_hash TEXT,       # hash of case ids + contents
  config_hash TEXT,
  seed INTEGER,
  adapter TEXT,
  grader TEXT,
  score_seen REAL,
  score_holdout REAL,
  score_perturbed REAL,    # null if no perturbations
  overfit_gap REAL,
  perturbation_drop REAL,  # null if no perturbations
  n_seen INTEGER,
  n_holdout INTEGER,
  is_baseline INTEGER,     # 0/1
  notes TEXT
)
case_results(
  id INTEGER PK,
  run_id INTEGER FK,
  case_id TEXT,
  split TEXT,              # seen | holdout | perturbed
  passed INTEGER,          # 0/1
  score REAL,              # for graded/partial-credit
  output TEXT,
  reason TEXT              # grader explanation (e.g., judge rationale)
)
```

## 4. Components (build each as an interface + implementations + tests)

### 4.1 Dataset loader (`dataset.py`)
- Load all `*.yaml`/`*.json` from configured glob(s).
- Validate; raise on duplicate ids.
- Compute `dataset_hash` (stable hash of sorted (id, input, expect)).
- Provide `cases()` and `case_by_id()`.

### 4.2 Splitter (`split.py`)
- `split(cases, seed, holdout_fraction) -> (seen, holdout)`.
- Deterministic: assign each case to holdout iff `hash(case.id + seed) mod 10_000 < holdout_fraction * 10_000`. Same inputs → same split, always.
- Provide `export_seen()` so a developer can export only the seen split to tune against (and be unable to peek at holdout).
- Guardrail: warn if holdout split is empty or < 5 cases.

### 4.3 Adapter (`adapters/`)
How Holdout calls the agent under test. Interface:

```python
class Adapter(ABC):
    @abstractmethod
    def run(self, case_input: str, metadata: dict) -> str: ...
```

Built-in adapters:
- **CallableAdapter** — wraps a Python function (`module:function`) the user points to in config.
- **ShellAdapter** — runs a shell command, passes input on stdin, reads stdout. (Works with any language/binary.)
- **HttpAdapter** — POSTs `{input, metadata}` to a URL, reads a JSON field.

Each adapter: timeout, error capture (a crash = a failed case, recorded, not a tool crash), and concurrency (run N cases in parallel with a configurable worker count).

### 4.4 Grader (`graders/`)
How we score an output against a case. Interface:

```python
class Grader(ABC):
    @abstractmethod
    def grade(self, case: Case, output: str) -> GradeResult: ...
    # GradeResult(passed: bool, score: float, reason: str)
```

Built-in graders:
- **ExactGrader** — normalized exact match.
- **ContainsGrader** — output contains expected substring(s).
- **RegexGrader** — output matches pattern.
- **NumericGrader** — parse number, compare within tolerance.
- **JsonGrader** — parse JSON, compare structurally (subset match option).
- **CallableGrader** — user Python function for arbitrary logic.
- **LlmJudgeGrader** (optional extra) — sends `(input, output, rubric)` to a model, parses a strict JSON verdict `{passed, score, reason}`. Provider-agnostic; default Anthropic Messages API; cheap model by default; deterministic-ish (temperature 0).

**Judge calibration (important):** ship `holdout judge-calibrate` that runs the judge over a small human-labeled set and reports agreement (e.g., Cohen's kappa / raw agreement). Warn loudly if agreement is low — an uncalibrated judge is a lie generator.

### 4.5 Perturbations (`perturbations/`)
Label-preserving mutations of holdout inputs to test robustness. Interface:

```python
class Perturbation(ABC):
    name: str
    @abstractmethod
    def apply(self, case: Case) -> Case: ...   # must preserve the correct answer
```

Built-in perturbations (start with the safe, label-preserving ones):
- **IrrelevantContext** — prepend/append benign irrelevant text.
- **Whitespace/Casing** — reformat without changing meaning.
- **Reorder** — reorder independent list items in the input.
- **Synonyms** — swap safe synonyms in the instruction (not the data).
- **Paraphrase** (optional, LLM-backed) — rephrase the instruction; must keep the answer valid. Gate behind a verification step: re-grade the *expected* answer to ensure the perturbation didn't break the label.

Design rule: a perturbation that can't guarantee label preservation for a given case must skip that case, not corrupt it.

### 4.6 Engine (`engine.py`)
Orchestrates a run:
1. Load dataset, split.
2. For each split (seen, holdout, [perturbed]): run adapter over cases (parallel), grade outputs.
3. Compute metrics.
4. Persist run + case_results.
5. Return a Run object for reporting/gating.

### 4.7 Metrics (`metrics.py`)
- `pass_rate(results) -> float`
- `overfit_gap = score_seen - score_holdout`
- `perturbation_drop = score_holdout - score_perturbed`
- Verdict logic: classify into `generalized` / `likely_overfit` / `brittle` / `inconclusive (too few cases)` based on configured thresholds.

### 4.8 Store (`store.py`)
- Init SQLite schema (idempotent).
- `record(run, case_results)`.
- `last_baseline()`, `set_baseline(run_id)`, `history(n)`.

### 4.9 Gate (`gate.py`)
- Compare current run to baseline:
  - FAIL if `score_holdout` dropped by more than `regression_tolerance`.
  - FAIL if `overfit_gap > overfit_threshold`.
  - FAIL if `perturbation_drop > brittleness_threshold` (when perturbations run).
- Return exit code 0/1 for CI, plus a human-readable reason and a markdown summary for PR comments.

### 4.10 Report (`report.py`)
- **Terminal**: a clean table — per-split scores, overfit gap (highlighted), verdict, top failing cases.
- **JSON**: machine-readable full results.
- **Markdown**: for PR comments (used by the Action).
- **HTML** (optional extra): a single self-contained file.

## 5. CLI (`cli.py`, Typer)

```
holdout init                 # scaffold holdout.yaml + cases/ + example
holdout run                  # run eval, print report, store run
    --seed INT
    --holdout FLOAT
    --perturb / --no-perturb
    --workers INT
    --report {table,json,md,html}
holdout gate                 # compare to baseline; exit nonzero for CI
holdout baseline set [RUN_ID]
holdout baseline show
holdout history [--n INT]
holdout dataset export --train [--out PATH]   # export ONLY the seen split
holdout judge-calibrate --labeled PATH        # check judge agreement
holdout generate --repo PATH                  # PHASE 6: auto-generate cases
```

Every command: helpful `--help`, sensible defaults, clear errors.

## 6. Config (`holdout.yaml`, Pydantic-validated)

```yaml
adapter:
  type: shell            # callable | shell | http
  command: "python my_agent.py"
dataset:
  paths: ["cases/**/*.yaml"]
split:
  seed: 42
  holdout: 0.30
grader:
  type: llm_judge        # exact | contains | regex | numeric | json | callable | llm_judge
  model: "<cheap-model-id>"   # confirm in Anthropic docs
  rubric: "Pass if the output correctly answers the task in the input."
perturbations:
  - irrelevant_context
  - whitespace
run:
  workers: 8
  timeout_seconds: 60
thresholds:
  overfit_gap: 0.15
  brittleness: 0.20
  regression_tolerance: 0.05
  min_holdout_cases: 5
storage:
  db_path: ".holdout/runs.db"
```

## 7. GitHub Action (`action/`, Phase 7)
A composite action that: installs holdout, runs `holdout run --report md` then `holdout gate`, posts the markdown report as a PR comment, and fails the job on a nonzero gate. Published to the GitHub Marketplace.

## 8. The toy agent (`examples/toy_agent/`)
Ship a tiny built-in agent + dataset (e.g., simple text tasks) so that `holdout init && holdout run` works out of the box with zero setup. This is both the demo and the dogfood target. Include one deliberately-overfit example so the README can show Holdout *catching* overfitting.

## 9. Stage 2+ (specified now, built in later phases)

- **Phase 6 — `holdout generate --repo`:** point Holdout at a repo; it mines tests, issues, and docstrings to auto-generate verifiable cases (and their graders). This is the wedge into the "environment generator" market. Generation is a token-heavy coding-agent task — exactly what scales with compute.
- **Phase 8 — failure corpus + hosted tier:** every run produces labeled data on how agents fail. Aggregating (opt-in) builds a proprietary dataset and powers a hosted dashboard / managed gate. This is the business and the moat.

## 10. Quality bar for "done"
- `pip install holdout` works on a clean machine.
- `holdout init && holdout run` produces an honest report in under a minute on the toy agent.
- The overfit example is visibly caught.
- `holdout gate` returns correct exit codes in CI.
- Test coverage on core (split, metrics, gate, graders) is thorough; determinism is tested.
