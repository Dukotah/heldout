"""Config models and loader for holdout.yaml."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, ValidationError

from heldout.metrics import Thresholds


class SplitCfg(BaseModel):
    seed: int = 42
    holdout: float = 0.30


class RunCfg(BaseModel):
    workers: int = 8
    timeout_seconds: int = 60


class StorageCfg(BaseModel):
    db_path: str = ".holdout/runs.db"


class ThresholdsCfg(BaseModel):
    overfit_gap: float = 0.15
    brittleness: float = 0.20
    regression_tolerance: float = 0.05
    min_holdout_cases: int = 5

    def to_thresholds(self) -> Thresholds:
        return Thresholds(
            overfit_gap=self.overfit_gap,
            brittleness=self.brittleness,
            regression_tolerance=self.regression_tolerance,
            min_holdout_cases=self.min_holdout_cases,
        )


class DatasetCfg(BaseModel):
    paths: list[str]


class Config(BaseModel):
    adapter: dict[str, Any]
    dataset: DatasetCfg
    grader: dict[str, Any] = Field(default_factory=lambda: {"type": "exact"})
    perturbations: list[str] = Field(default_factory=list)
    split: SplitCfg = Field(default_factory=SplitCfg)
    run: RunCfg = Field(default_factory=RunCfg)
    storage: StorageCfg = Field(default_factory=StorageCfg)
    thresholds: ThresholdsCfg = Field(default_factory=ThresholdsCfg)


class ConfigError(Exception):
    """Raised when holdout.yaml is missing or invalid."""


def load_config(path: str | Path) -> Config:
    p = Path(path)
    if not p.exists():
        raise ConfigError(
            f"No config at {p}. Run `holdout init` to scaffold one, or pass --config."
        )
    raw = yaml.safe_load(p.read_text()) or {}
    try:
        return Config(**raw)
    except ValidationError as e:
        raise ConfigError(f"Invalid {p}:\n{e}") from e
