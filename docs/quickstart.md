# Quickstart

Get from zero to a verdict in about a minute.

## 1. Install

```bash
pip install heldout
```

For the optional LLM judge, install the extra:

```bash
pip install "heldout[judge]"
```

## 2. See the catch on the bundled toy agent

The repo ships a tiny agent with a deliberately overfit twin so you can watch
Heldout catch memorization before you wire up your own agent.

```bash
cd examples/toy_agent

heldout run -c holdout.yaml           # a real, generalizing agent -> PASS
heldout run -c holdout.overfit.yaml   # an agent that "studied the seen split" -> caught
```

The second run shows a high **overfit gap**: ~100% on the seen split, near-zero
on the holdout split, verdict `likely overfit`. That gap is the whole point.

## 3. Point it at your own agent

```bash
heldout init          # scaffolds holdout.yaml, cases/, and a stub agent
```

Edit `holdout.yaml` to call your agent and load your cases:

```yaml
adapter:
  type: shell
  command: "python my_agent.py"   # reads input on stdin, prints output on stdout
dataset:
  paths: ["cases/*.yaml"]
grader:
  type: exact                      # exact | contains | regex | numeric | llm_judge
split:
  seed: 42
  holdout: 0.30
```

Write cases as a YAML list:

```yaml
- id: greet-001
  input: "Say hello to Sam"
  expect: "Hello, Sam!"
  tags: [greeting]
```

Then:

```bash
heldout run           # print the report
```

## 4. Gate CI on it

```bash
heldout run                  # produces run #1
heldout baseline set 1       # bless a good run as the baseline
heldout gate                 # exits nonzero if a later run regresses or overfits
```

Drop `heldout gate` into CI and a regression can't merge. See
[recipes.md](recipes.md) for a ready-to-paste GitHub Actions step.

## Next

- [concepts.md](concepts.md) — what seen / holdout / overfit gap / gate actually mean.
- [recipes.md](recipes.md) — common setups: shell agents, LLM judges, CI gates.
