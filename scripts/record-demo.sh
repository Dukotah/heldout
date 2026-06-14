#!/usr/bin/env bash
#
# record-demo.sh — drive the overfit-catch demo end to end for an asciinema/GIF.
#
# This is the money shot of the README: an agent that aces its own test suite,
# then Heldout revealing it memorized instead of learned. Run it under a
# recorder, e.g.:
#
#     asciinema rec -c "scripts/record-demo.sh" heldout-demo.cast
#     # then: agg heldout-demo.cast heldout-demo.gif
#
# Requires: heldout installed (`pip install -e .` from the repo root).

set -euo pipefail

# Pretty, slow-ish typing so the recording is readable.
say() { printf "\033[1;36m$ %s\033[0m\n" "$*"; }
pause() { sleep "${DEMO_PAUSE:-1.5}"; }

cd "$(dirname "$0")/../examples/toy_agent"

clear
echo "# Heldout — the fair exam for AI agents"
echo "# First, a normal agent. It passes its tests:"
pause

say "heldout run -c holdout.yaml"
heldout run -c holdout.yaml --no-record
pause

echo
echo "# Green across the board. Looks done. Ship it?"
echo "# Now the SAME-LOOKING agent that was tuned against the seen cases:"
pause

say "heldout run -c holdout.overfit.yaml"
heldout run -c holdout.overfit.yaml --no-record
pause

echo
echo "# 100% on what it saw, ~0% on what it didn't."
echo "# It memorized the exam. Heldout caught what green tests hid."
pause
