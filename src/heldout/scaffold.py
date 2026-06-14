"""Templates for `holdout init`."""

from __future__ import annotations

CONFIG_TEMPLATE = """# Heldout configuration.
adapter:
  # How Heldout calls your agent. Options: callable | shell
  type: shell
  command: "python my_agent.py"   # reads input on stdin, prints output on stdout
dataset:
  paths: ["cases/*.yaml"]
grader:
  type: exact        # exact | contains | regex | numeric
perturbations:
  - irrelevant_context
  - whitespace
split:
  seed: 42
  holdout: 0.30      # 30% of cases are hidden from you and used as the real exam
run:
  workers: 8
  timeout_seconds: 60
storage:
  db_path: ".holdout/runs.db"
thresholds:
  overfit_gap: 0.15
  brittleness: 0.20
  regression_tolerance: 0.05
  min_holdout_cases: 5
"""

EXAMPLE_CASES = """# Each case: a unique id, an input for your agent, and the expected answer.
- id: example-001
  input: "reverse: hello"
  expect: "olleh"
- id: example-002
  input: "upper: world"
  expect: "WORLD"
"""

EXAMPLE_AGENT = """import sys

def solve(text: str) -> str:
    op, _, arg = text.partition(":")
    op, arg = op.strip().lower(), arg.strip()
    if op == "reverse":
        return arg[::-1]
    if op == "upper":
        return arg.upper()
    return "?"

if __name__ == "__main__":
    print(solve(sys.stdin.read()), end="")
"""
