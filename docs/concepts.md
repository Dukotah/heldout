# Concepts

Heldout has a small vocabulary. Learn these five terms and the whole tool makes
sense.

## The split: seen vs. holdout

Your dataset is one pile of cases. Heldout deterministically divides it:

- **seen split** — the cases you are allowed to look at and tune against.
- **holdout split** — cases withheld from you. This is the *real exam*.

The split is a pure function of each case's `id` and your `seed`, so the same
case always lands on the same side. Same seed + same dataset = same split,
forever. That determinism is what makes CI stable and results reproducible.

> You can hand a teammate only the seen split (`export_seen`) so they literally
> cannot tune against the holdout. The exam stays sealed.

## Overfit gap

```
overfit_gap = score_seen − score_holdout
```

A small gap means your agent does about as well on cases it never saw — it
**generalized**. A large gap means it aced the cases you tuned against and
flopped on the rest — it **memorized**. The overfit gap is the number that
turns "looks done" into "is done."

## Perturbation drop

Heldout also makes harmless, label-preserving edits to holdout cases —
irrelevant context, whitespace, reordering — and re-runs them.

```
perturbation_drop = score_holdout − score_perturbed
```

A real solution shrugs these off (small drop). A brittle one that latched onto
surface patterns falls apart (large drop). A perturbation that can't guarantee
the answer is preserved **skips that case** rather than corrupt the label.

## Verdict

From those two numbers plus your thresholds, Heldout classifies each run:

| Verdict | Meaning |
|---|---|
| `generalized` | small overfit gap and small perturbation drop — healthy. |
| `likely_overfit` | overfit gap over threshold — memorized, didn't learn. |
| `brittle` | holds up on holdout but collapses under perturbation. |
| `inconclusive` | too few holdout cases to judge — add more cases. |

## Baseline and the gate

- **baseline** — a past run you bless as "known good."
- **gate** — a CI check (`heldout gate`) that fails the build when the current
  run regresses against the baseline, overfits, or turns brittle. It returns a
  nonzero exit code and a markdown summary suitable for a PR comment.

That's the loop: **run → read the gap → bless a baseline → gate every change.**
