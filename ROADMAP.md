# ROADMAP.md — Holdout, from empty repo to product

Eight phases. Phases 0–5 produce a launchable open-source tool. Phases 6–8 climb from "tool devs love" to "infrastructure with a moat." Each phase has a **goal**, **deliverables**, and an **exit criterion** you can check before moving on. The matching prompts are in `BUILD-PROMPTS.md`.

Time estimates assume you, motivated, driving Claude Code in focused sessions. They're directional, not promises.

---

## Phase 0 — Foundation (½–1 day)
**Goal:** a clean, green, installable skeleton.
**Deliverables:** repo scaffold per `CLAUDE.md` layout; `pyproject.toml` with `uv`; Ruff + Pyright + pytest configured; `Makefile` with `make check`; a trivial passing test; our own GitHub Actions CI running `make check`; `LICENSE` (Apache-2.0); skeleton `README.md`.
**Exit:** `uv run holdout --help` prints; `make check` is green; CI is green on the first commit.

## Phase 1 — The core eval loop (2–4 days)
**Goal:** prove the fair-exam concept end to end on the toy agent.
**Deliverables:** Case model + loader; deterministic splitter (tested for determinism); `CallableAdapter` + `ShellAdapter`; `ExactGrader` + `ContainsGrader`; engine that runs seen + holdout and grades; `metrics.py` with overfit gap; terminal report; `holdout init` + `holdout run`; the toy agent + dataset including one deliberately-overfit case.
**Exit:** `holdout init && holdout run` on the toy agent prints seen/holdout scores and an overfit gap, and visibly flags the overfit example. Determinism test passes.

## Phase 2 — Robustness via perturbations (2–3 days)
**Goal:** catch brittle agents, not just overfit ones.
**Deliverables:** Perturbation interface; `IrrelevantContext`, `Whitespace`, `Reorder` (all label-preserving with skip-on-unsafe); perturbed split wired into the engine; `perturbation_drop` metric; verdict logic (`generalized` / `likely_overfit` / `brittle` / `inconclusive`); report shows all three splits.
**Exit:** running with `--perturb` shows a perturbation drop and a correct verdict on the toy agent; a perturbation that can't preserve a label is skipped, not corrupted.

## Phase 3 — Memory + the CI gate (2–3 days)
**Goal:** turn it from a one-shot check into a regression smoke alarm.
**Deliverables:** SQLite store; `holdout history`; `holdout baseline set/show`; `gate.py` with regression/overfit/brittleness checks and correct exit codes; `holdout gate` command; markdown report renderer.
**Exit:** set a baseline, intentionally worsen the toy agent, run `holdout gate` → it exits nonzero and explains why. Improve it → exits zero.

## Phase 4 — Real graders + polish (3–5 days)
**Goal:** make it useful on real tasks, not just toys.
**Deliverables:** `NumericGrader`, `JsonGrader`, `RegexGrader`, `CallableGrader`; `LlmJudgeGrader` (optional extra) with provider-agnostic interface + Anthropic default; `holdout judge-calibrate`; `HttpAdapter`; parallel execution + timeouts + robust error capture; `--report json|md|html`; config validation with friendly errors; thorough docstrings.
**Exit:** Holdout evaluates a non-toy agent of your choice with an LLM judge; calibration reports agreement; HTML/JSON/MD reports all render.

## Phase 5 — Package, document, launch (3–5 days)
**Goal:** a stranger can install it and get value in 5 minutes, and the world hears about it.
**Deliverables:** polished `README.md` (the overfit-catch demo front and center); a `docs/` quickstart + concepts + recipes; 2–3 runnable `examples/`; publish to PyPI (`pip install holdout`); a short demo GIF/asciinema; `CONTRIBUTING.md`, issue templates, a `CHANGELOG`; tag `v0.1.0`.
**Exit:** clean-machine `pip install holdout` → `holdout init && holdout run` works; docs answer the first three questions a new user asks. **Then launch** (see GTM below).

## Phase 6 — Auto-generate cases (the wedge upgrade) (1–2 weeks)
**Goal:** remove the "but I have to write test cases" friction and step toward the environment-generator market.
**Deliverables:** `holdout generate --repo PATH` — mines a repo's tests, issues, and docstrings to propose verifiable cases + suggested graders; human-in-the-loop review/accept flow; provenance on each generated case. This is the token-hungry feature — generation + self-verification scales directly with compute.
**Exit:** point it at a real repo, get a usable starter dataset you'd actually keep after light editing.

## Phase 7 — Distribution surfaces (1 week)
**Goal:** meet developers where they already are.
**Deliverables:** the published **GitHub Action** (PR comment + gate); a **pytest plugin** so Holdout runs inside existing test suites; example CI configs for the common setups.
**Exit:** open a PR in a demo repo → the Action comments a report and blocks a seeded regression.

## Phase 8 — The moat: failure corpus + hosted tier (ongoing)
**Goal:** turn usage into a compounding asset and a business.
**Deliverables:** opt-in anonymized aggregation of how agents fail (a proprietary dataset the labs can't get); a hosted dashboard + team gate as the paid tier; managed baselines and history.
**Exit:** first external teams running gates in CI; first opt-in data flowing; a paid tier defined.

---

## Go-to-market (adoption-first, because that's the winnable game)

Holdout wins by **bottom-up developer adoption**, not sales. The plan:

1. **Lead with the uncomfortable demo.** The hook is one GIF: an agent passing its test suite, then Holdout revealing it's overfit. That single image is the pitch.
2. **Launch where builders are:** a clear Show HN / launch post, the relevant subreddits and Discords for people building agents, and a thread that *shows the catch*. Tag the post to the "evals are the bottleneck" conversation that's already hot.
3. **Be the sharp opinion, not a neutral tool.** Position explicitly against "green tests mean nothing if you tuned against them." Opinionated tools spread; neutral ones don't.
4. **Reduce time-to-value to minutes.** `pip install` → `init` → `run` on the bundled toy agent must produce a wow before any setup. Zero-config first run is a growth feature.
5. **Court a few lighthouse users** building real agents; turn their results into case studies.
6. **Open-source community as moat:** responsive issues, easy `Perturbation`/`Grader` contributions, a public roadmap. Contributors become evangelists.

## Success metrics (what to watch)

- **Phase 5 launch:** GitHub stars trajectory, PyPI installs, time-to-first-successful-run, "it caught my overfit agent" testimonials.
- **Phase 6–7:** repos with a Holdout config committed; Actions installed; weekly active gates.
- **Phase 8:** teams running gates in CI; opt-in datasets contributed; conversion to paid.
- **The funding signal (if you go that route):** a real adoption curve on a frontier-relevant problem is exactly the traction that turns "solo founder + idea" into "fundable." Adoption is the application.

## Risk register (and the mitigation baked into the plan)

| Risk | Why it matters | Mitigation |
|---|---|---|
| "Just another eval dashboard" | Funded incumbents exist | The anti-overfitting / fair-exam framing is the loud center; never blur into generic eval |
| Perturbations corrupt labels | Produces false signals, destroys trust | Skip-on-unsafe rule; verify label preservation; start with provably-safe perturbations |
| LLM judge is unreliable | An uncalibrated judge invents verdicts | `judge-calibrate` ships in the same phase as the judge; warn loudly on low agreement |
| Scope creep into a platform | Kills the solo timeline | Phases 0–5 are strictly the CLI tool; no server/accounts until Phase 8 |
| Determinism bugs | Flaky CI gate erodes trust instantly | Determinism is unit-tested from Phase 1 |
| Market consolidates (RL-env layer) | Window closes | Win developers via the friendly OSS wedge first; the corpus/moat compounds while you're small |

## What "finished" means, restated
**Stage-1 finished (end of Phase 5):** anyone can `pip install holdout`, point it at their agent, learn in minutes whether it generalized, and gate regressions in CI. **Product-finished (through Phase 8):** a tool developers adopt bottom-up that climbs into auto-generated environments and a proprietary failure-data moat — the friendly front door to the biggest-money problem in AI.
