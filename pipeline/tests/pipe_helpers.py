"""Shared helpers for pipeline tests.

Named pipe_helpers (not helpers) so combined multi-suite pytest runs never
collide with scanner/tests/helpers.py over the bare 'helpers' module name.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def load_schema_sql() -> str:
    """The canonical DDL, shared verbatim with production code."""
    return (REPO_ROOT / "ledger" / "schema.sql").read_text(encoding="utf-8")


def apply_schema(conn: sqlite3.Connection) -> sqlite3.Connection:
    conn.executescript(load_schema_sql())
    return conn


def load_fixture_hypotheses() -> list[dict]:
    """The hand-written hypotheses file, parsed with the production loader."""
    from dilate_pipe import harness

    return harness.load_hypotheses(REPO_ROOT / "artifacts" / "hypotheses.jsonl")
