"""A tiny calculator agent for the shell adapter.

Reads a word problem on stdin (e.g. "What is 14 + 9?"), finds the arithmetic
expression, and prints the numeric answer on stdout. It ignores surrounding
prose, so it stays robust to Heldout's irrelevant-context perturbation.
"""

import re
import sys

_OPS = {
    "+": lambda a, b: a + b,
    "-": lambda a, b: a - b,
    "*": lambda a, b: a * b,
    "/": lambda a, b: a / b,
}


def solve(text: str) -> str:
    match = re.search(r"(-?\d+)\s*([+\-*/])\s*(-?\d+)", text)
    if not match:
        return "no expression found"
    a, op, b = int(match.group(1)), match.group(2), int(match.group(3))
    result = _OPS[op](a, b)
    # Print integers without a trailing .0 so exact-looking answers read cleanly.
    return str(int(result)) if result == int(result) else str(result)


if __name__ == "__main__":
    print(solve(sys.stdin.read()))
