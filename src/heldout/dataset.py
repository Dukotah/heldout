"""Case model and dataset loading/validation."""

from __future__ import annotations

import glob
import hashlib
import json
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class Case(BaseModel):
    """One evaluation item."""

    id: str
    input: str
    expect: Any = None
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class DatasetError(Exception):
    """Raised when a dataset is malformed."""


class Dataset:
    """A validated collection of cases."""

    def __init__(self, cases: list[Case]) -> None:
        ids = [c.id for c in cases]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise DatasetError(f"Duplicate case ids: {', '.join(dupes)}")
        if not cases:
            raise DatasetError("Dataset is empty.")
        self._cases = cases
        self._by_id = {c.id: c for c in cases}

    def cases(self) -> list[Case]:
        return list(self._cases)

    def case_by_id(self, case_id: str) -> Case:
        return self._by_id[case_id]

    def __len__(self) -> int:
        return len(self._cases)

    def hash(self) -> str:
        """Stable hash of the dataset's identity and contents."""
        h = hashlib.sha256()
        for c in sorted(self._cases, key=lambda x: x.id):
            h.update(c.id.encode())
            h.update(b"\x00")
            h.update(c.input.encode())
            h.update(b"\x00")
            h.update(json.dumps(c.expect, sort_keys=True, default=str).encode())
            h.update(b"\x00")
        return h.hexdigest()[:16]


def _load_one_file(path: Path) -> list[Case]:
    raw = (
        yaml.safe_load(path.read_text())
        if path.suffix in {".yaml", ".yml"}
        else json.loads(path.read_text())
    )
    if not isinstance(raw, list):
        raise DatasetError(f"{path}: expected a list of cases, got {type(raw).__name__}")
    out: list[Case] = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise DatasetError(f"{path}[{i}]: each case must be a mapping")
        try:
            out.append(Case(**item))
        except Exception as e:  # noqa: BLE001
            raise DatasetError(f"{path}[{i}]: invalid case: {e}") from e
    return out


def load_dataset(paths: list[str], base_dir: Path | None = None) -> Dataset:
    """Load and validate all cases matching the given glob paths."""
    base = base_dir or Path.cwd()
    files: list[Path] = []
    for pattern in paths:
        matched = sorted(glob.glob(str(base / pattern), recursive=True))
        files.extend(Path(m) for m in matched)
    if not files:
        raise DatasetError(f"No case files matched: {paths} (base={base})")
    cases: list[Case] = []
    for f in files:
        cases.extend(_load_one_file(f))
    return Dataset(cases)
