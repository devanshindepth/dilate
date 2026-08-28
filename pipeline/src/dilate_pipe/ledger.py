"""SQLite temporal-ledger persistence (ledger/schema.sql is the contract).

The ledger carries the domain memory that survives across runs and TrueForge
sessions: runs, seams, hypotheses, missions, findings, approvals. Re-runs join
on (repo_url, seam fingerprint) to report defused / regressed / new bombs.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]  # .../dilate
SCHEMA_SQL = (REPO_ROOT / "ledger" / "schema.sql").read_text(encoding="utf-8")


def open_db(path: str | Path) -> sqlite3.Connection:
    """Open (creating if needed) a ledger database with the canonical schema."""
    conn = sqlite3.connect(str(path))
    conn.executescript(SCHEMA_SQL)  # IF NOT EXISTS everywhere → idempotent
    return conn


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_run_started(db_path: str | Path, repo_url: str, repo_sha: str = "") -> str:
    run_id = "RUN-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    with open_db(db_path) as con:
        con.execute(
            "INSERT INTO runs (id, repo_url, repo_sha, started_at) VALUES (?, ?, ?, ?)",
            (run_id, repo_url, repo_sha, _now_iso()),
        )
    return run_id


def record_hypotheses(db_path: str | Path, hyps: list[dict[str, Any]]) -> int:
    """Insert hypotheses WITHOUT clobbering existing lifecycle status.

    Re-registering a hypothesis (resume, re-run against the same ledger) must
    not reset a 'confirmed'/'refuted' row back to 'pending' — only the
    descriptive columns are updated on conflict."""
    rows = [
        (
            h["hyp_id"],
            json.dumps(h.get("seam_ids", [])),
            h["claim"],
            ";".join(h.get("boundary_instants", [])),
            float(h.get("priority", 0.5)),
        )
        for h in hyps
    ]
    with open_db(db_path) as con:
        con.executemany(
            "INSERT INTO hypotheses"
            " (id, seam_ids, claim, boundary_instant, priority, status)"
            " VALUES (?, ?, ?, ?, ?, 'pending')"
            " ON CONFLICT(id) DO UPDATE SET"
            " seam_ids=excluded.seam_ids, claim=excluded.claim,"
            " boundary_instant=excluded.boundary_instant,"
            " priority=excluded.priority",
            rows,
        )
    return len(rows)


def record_mission(db_path: str | Path, mission_id: str, hypothesis_id: str,
                   manifest_path: str) -> None:
    with open_db(db_path) as con:
        con.execute(
            "INSERT OR REPLACE INTO missions (id, hypothesis_id, manifest_path, status)"
            " VALUES (?, ?, ?, 'created')",
            (mission_id, hypothesis_id, manifest_path),
        )


def set_mission_status(db_path: str | Path, mission_id: str, status: str) -> None:
    if status not in {"created", "running", "done", "failed", "invalid_clock"}:
        raise ValueError(f"invalid mission status: {status!r}")
    with open_db(db_path) as con:
        cur = con.execute("UPDATE missions SET status=? WHERE id=?", (status, mission_id))
        if cur.rowcount == 0:
            raise ValueError(f"unknown mission {mission_id!r}")


def set_hypothesis_status(db_path: str | Path, hyp_id: str, status: str) -> None:
    if status not in {"pending", "missioned", "confirmed", "refuted"}:
        raise ValueError(f"invalid hypothesis status: {status!r}")
    with open_db(db_path) as con:
        cur = con.execute("UPDATE hypotheses SET status=? WHERE id=?", (status, hyp_id))
        if cur.rowcount == 0:
            raise ValueError(f"unknown hypothesis {hyp_id!r}")


def record_finding(db_path: str | Path, finding: dict[str, Any]) -> None:
    with open_db(db_path) as con:
        con.execute(
            "INSERT OR REPLACE INTO findings"
            " (id, run_id, seam_ids, klass, title, t_baseline, t_warped, divergence,"
            "  repro_cmd, severity, confidence, reducer_evidence_path, human_status)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                finding["id"],
                finding.get("run_id"),
                json.dumps(finding.get("seam_ids", [])),
                finding["klass"],
                finding["title"],
                finding["t_baseline"],
                finding["t_warped"],
                finding["divergence"],
                finding.get("repro_cmd"),
                finding.get("severity"),
                finding.get("confidence"),
                finding.get("reducer_evidence_path"),
                finding.get("human_status", "unreviewed"),
            ),
        )


def finish_run(db_path: str | Path, run_id: str, verdict_summary: str = "") -> None:
    with open_db(db_path) as con:
        con.execute(
            "UPDATE runs SET finished_at=?, verdict_summary=? WHERE id=?",
            (_now_iso(), verdict_summary, run_id),
        )


def load_hypotheses(db_path: str | Path) -> list[dict[str, Any]]:
    with open_db(db_path) as con:
        rows = con.execute(
            "SELECT id, seam_ids, claim, boundary_instant, priority, status FROM hypotheses"
        ).fetchall()
    out = []
    for hyp_id, seam_ids, claim, instants, priority, status in rows:
        out.append({
            "hyp_id": hyp_id,
            "seam_ids": json.loads(seam_ids),
            "claim": claim,
            "boundary_instants": instants.split(";") if instants else [],
            "priority": priority,
            "status": status,
        })
    return out
