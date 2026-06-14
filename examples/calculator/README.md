# Calculator example

A second, self-contained example beyond the toy agent — this one uses a
**different adapter and grader** to show the range:

- **shell adapter** — Heldout runs `python solver.py`, piping each problem in on
  stdin and reading the answer from stdout. Any stdin/stdout program works the
  same way, in any language.
- **numeric grader** — the answer is parsed as a number and compared within a
  tolerance, so "23", "23.0", and " 23 " all count.

The `solver.py` agent actually *computes* the answer instead of memorizing it,
so it generalizes to the held-out problems and stays robust when Heldout
prepends irrelevant context.

## Run it

```bash
cd examples/calculator
heldout run -c holdout.yaml
```

Expected: high scores on both the seen and holdout splits, a small overfit gap,
and a `generalized` verdict — the opposite of the toy agent's overfit twin.
