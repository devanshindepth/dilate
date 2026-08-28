"""Tests for the SQLite temporal-ledger persistence layer."""

from __future__ import annotations

import sqlite3

import pipe_helpers
from dilate_pipe import ledger


def test_open_uses_canonical_schema(tmp_path):
    db = ledger.open_db(tmp_path / "ledger.sqlite3")
    tables = {
        r[0]
        for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    }
    assert {"runs", "seams", "hypotheses", "missions", "findings", "approvals"} <= tables


def test_schema_matches_repo_ddl():
    """Production DDL must be byte-identical to ledger/schema.sql."""
    conn = sqlite3.connect(":memory:")
    conn.executescript(pipe_helpers.load_schema_sql())
    repo_ddl = pipe_helpers.load_schema_sql().strip()
    assert ledger.SCHEMA_SQL.strip() == repo_ddl


def test_run_lifecycle_roundtrip(tmp_path):
    db_path = tmp_path / "ledger.sqlite3"
    run_id = ledger.record_run_started(db_path, repo_url="fixtures/py-expiry", repo_sha="abc123")

    ledger.record_hypotheses(db_path, [
        {"hyp_id": "HYP-0001", "seam_ids": ["SEAM-py-0004"], "claim": "cutoff flips is_active",
         "boundary_instants": ["2027-02-28T23:59:59+00:00"], "priority": 0.9, "status": "pending"},
        {"hyp_id": "HYP-0002", "seam_ids": ["SEAM-py-0008"], "claim": "naive 30d extension drifts",
         "boundary_instants": ["2026-03-07T12:00:00-05:00"], "priority": 0.7, "status": "pending"},
    ])
    ledger.record_mission(db_path, mission_id="M-0001", hypothesis_id="HYP-0001",
                          manifest_path="missions/M-0001/manifest.json")
    ledger.set_mission_status(db_path, "M-0001", "done")
    ledger.record_finding(db_path, {
        "id": "F-0001", "run_id": run_id, "seam_ids": ["SEAM-py-0004"], "klass": "expiry",
        "title": "is_active flips at hardcoded cutoff",
        "t_baseline": "2027-02-28T23:59:59+00:00", "t_warped": "2027-03-01T00:00:01+00:00",
        "divergence": "active True -> False", "repro_cmd": "make repro-F0001",
        "severity": "high", "confidence": 0.99,
        "reducer_evidence_path": "findings/F-0001.evidence.json", "human_status": "unreviewed",
    })
    ledger.finish_run(db_path, run_id, verdict_summary="1 finding")

    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT verdict_summary FROM runs").fetchone()[0] == "1 finding"
        rows = con.execute("SELECT id, status FROM hypotheses ORDER BY id").fetchall()
        assert rows == [("HYP-0001", "pending"), ("HYP-0002", "pending")]
        assert con.execute("SELECT status FROM missions WHERE id='M-0001'").fetchone()[0] == "done"
        f = con.execute(
            "SELECT klass, severity, human_status FROM findings WHERE id='F-0001'"
        ).fetchone()
        assert f == ("expiry", "high", "unreviewed")
    finally:
        con.close()


def test_finding_requires_known_severity(tmp_path):
    db_path = tmp_path / "ledger.sqlite3"
    bad = {"id": "F-9999", "klass": "expiry", "title": "x", "t_baseline": "2027-01-01T00:00:00+00:00",
           "t_warped": "2027-01-01T00:00:01+00:00", "divergence": "d", "severity": "catastrophic"}
    try:
        ledger.record_finding(db_path, bad)
    except sqlite3.IntegrityError:
        pass  # CHECK constraint must reject unknown severities
    else:
        raise AssertionError("severity CHECK constraint did not fire")


def test_reopen_is_idempotent(tmp_path):
    db_path = tmp_path / "ledger.sqlite3"
    ledger.open_db(db_path).close()
    ledger.open_db(db_path).close()  # second open must not re-create or fail
