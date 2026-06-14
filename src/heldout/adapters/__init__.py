"""Adapters: how Heldout calls the agent under test."""

from __future__ import annotations

import importlib
import os
import subprocess
import sys
from abc import ABC, abstractmethod
from typing import Any


class AdapterError(Exception):
    """Raised when an adapter cannot be constructed or run."""


class Adapter(ABC):
    """Interface for invoking the agent under test."""

    @abstractmethod
    def run(self, case_input: str, metadata: dict[str, Any]) -> str:
        """Run the agent on one input and return its output as text.

        May raise; the engine records a raised exception as a failed case.
        """


class CallableAdapter(Adapter):
    """Wraps a Python callable referenced as 'module.path:function'."""

    def __init__(self, target: str) -> None:
        if ":" not in target:
            raise AdapterError(f"CallableAdapter target must be 'module:function', got '{target}'")
        mod_name, func_name = target.split(":", 1)
        cwd = os.getcwd()
        if cwd not in sys.path:
            sys.path.insert(0, cwd)
        try:
            module = importlib.import_module(mod_name)
            self._fn = getattr(module, func_name)
        except (ImportError, AttributeError) as e:
            raise AdapterError(f"Could not import callable '{target}': {e}") from e

    def run(self, case_input: str, metadata: dict[str, Any]) -> str:
        return str(self._fn(case_input, metadata))


class ShellAdapter(Adapter):
    """Runs a shell command, passing input on stdin and reading stdout."""

    def __init__(self, command: str, timeout_seconds: int = 60) -> None:
        self._command = command
        self._timeout = timeout_seconds

    def run(self, case_input: str, metadata: dict[str, Any]) -> str:
        try:
            proc = subprocess.run(
                self._command,
                shell=True,
                input=case_input,
                capture_output=True,
                text=True,
                timeout=self._timeout,
            )
        except subprocess.TimeoutExpired as e:
            raise AdapterError(f"Agent timed out after {self._timeout}s") from e
        if proc.returncode != 0:
            raise AdapterError(
                f"Agent exited with code {proc.returncode}: {proc.stderr.strip()[:500]}"
            )
        return proc.stdout


def build_adapter(spec: dict[str, Any]) -> Adapter:
    """Construct an adapter from a config mapping."""
    kind = spec.get("type")
    if kind == "callable":
        return CallableAdapter(spec["target"])
    if kind == "shell":
        return ShellAdapter(spec["command"], spec.get("timeout_seconds", 60))
    raise AdapterError(f"Unknown adapter type: {kind!r}")
