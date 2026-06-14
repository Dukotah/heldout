"""SQLite run history and baseline management."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from heldout.engine import RunResult

_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    dataset_hash TEXT,
    seed INTEGER,
    adapter TEXT,
    grader TEXT,
    score_seen REAL,
    score_holdout REAL,
    score_perturbed REAL,
    overfit_gap REAL,
    perturbation_drop REAL,
    n_seen INTEGER,
    n_holdout INTEGER,
    verdict TEXT,
    is_baseline INTEGER DEFAULT 0,
    notes TEXT
);
CREATE TABLE IF NOT EXISTS case_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    case_id TEXT,
    split TEXT,
    passed INTEGER,
    score REAL,
    output TEXT,
    reason TEXT,
    perturbation TEXT,
    FOREIGN KEY(run_id) REFERENCES runs(id)
);
"""


@dataclass
class RunRow:
    id: int
    ts: str
    score_seen: float
    score_holdout: float
    score_perturbed: float | None
    overfit_gap: float
    perturbation_drop: float | None
    verdict: str
    is_baseline: bool


class Store:
    def __init__(self, db_path: str | Path) -> None:
        self._path = Path(db_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self._path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    def record(self, run: RunResult, notes: str = "") -> int:
        m = run.metrics
        cur = self._conn.execute(
            """INSERT INTO runs (ts, dataset_hash, seed, adapter, grader, score_seen,
               score_holdout, score_perturbed, overfit_gap, perturbation_drop, n_seen,
               n_holdout, verdict, notes)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                datetime.now(UTC).isoformat(timespec="seconds"),
                run.dataset_hash,
                run.seed,
                run.adapter_name,
                run.grader_name,
                m.score_seen,
                m.score_holdout,
                m.score_perturbed,
                m.overfit_gap,
                m.perturbation_drop,
                m.n_seen,
                m.n_holdout,
                run.verdict,
                notes,
            ),
        )
        run_id = int(cur.lastrowid)
        self._conn.executemany(
            """INSERT INTO case_results (run_id, case_id, split, passed, score, output,
               reason, perturbation) VALUES (?,?,?,?,?,?,?,?)""",
            [
                (
                    run_id,
                    r.case_id,
                    r.split,
                    int(r.passed),
                    r.score,
                    r.output[:2000],
                    r.reason[:1000],
                    r.perturbation,
                )
                for r in run.results
            ],
        )
        self._conn.commit()
        return run_id

    def _row(self, r: sqlite3.Row) -> RunRow:
        return RunRow(
            id=r["id"],
            ts=r["ts"],
            score_seen=r["score_seen"],
            score_holdout=r["score_holdout"],
            score_perturbed=r["score_perturbed"],
            overfit_gap=r["overfit_gap"],
            perturbation_drop=r["perturbation_drop"],
            verdict=r["verdict"],
            is_baseline=bool(r["is_baseline"]),
        )

    def history(self, n: int = 10) -> list[RunRow]:
        rows = self._conn.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (n,)).fetchall()
        return [self._row(r) for r in rows]

    def last_baseline(self) -> RunRow | None:
        r = self._conn.execute(
            "SELECT * FROM runs WHERE is_baseline = 1 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return self._row(r) if r else None

    def get(self, run_id: int) -> RunRow | None:
        r = self._conn.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        return self._row(r) if r else None

    def set_baseline(self, run_id: int) -> None:
        if self.get(run_id) is None:
            raise ValueError(f"No run with id {run_id}")
        self._conn.execute("UPDATE runs SET is_baseline = 0")
        self._conn.execute("UPDATE runs SET is_baseline = 1 WHERE id = ?", (run_id,))
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()
