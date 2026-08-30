"""Dilate Console — data-layer tests.

The console is a view over the pipeline's own artifacts; these tests pin the
read models against synthetic ledgers/finding dirs shaped exactly like the
real ones (schema.sql contract + reducer F-*.json / evidence format).
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

CONSOLE_SRC = Path(__file__).resolve().parents[1] / "src"
REPO_ROOT = CONSOLE_SRC.parents[1]
sys.path.insert(0, str(CONSOLE_SRC))
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_console import data  # noqa: E402
from dilate_pipe import ledger  # noqa: E402


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    p = tmp_path / "ledger.sqlite3"
    ledger.record_run_started(p, repo_url="demo-repo")
    ledger.record_hypotheses(p, [{
        "hyp_id": "HYP-0001", "seam_ids": ["SEAM-py-0001"],
        "claim": "c", "boundary_instants": ["2027-03-01T00:00:01+00:00"],
        "priority": 0.9,
    }])
    ledger.record_mission(p, "M-0001", "HYP-0001",
                          "missions/M-0001/manifest.json")
    ledger.record_finding(p, FINDING)
    return p


FINDING = {
    "id": "F-0001",
    "run_id": None,  # filled after the run row exists
    "seam_ids": ["SEAM-py-0001"],
    "klass": "expiry",
    "title": "is_active flips at hardcoded cutoff",
    "t_baseline": "2026-08-24T08:37:55.887569",
    "t_warped": "2027-02-28T23:59:59+00:00",
    "divergence": "active_flags cust-002 True -> False",
    "repro_cmd": "docker run --rm …",
    "severity": "high",
    "confidence": 0.98,
}


# -- overview ---------------------------------------------------------------

def test_overview_counts_real_rows(db: Path) -> None:
    o = data.overview(db)
    assert o["findings_total"] == 1
    assert o["findings_by_severity"] == {"high": 1}
    assert o["findings_unreviewed"] == 1
    assert o["hypotheses_by_status"] == {"pending": 1}
    assert o["missions_by_status"] == {"created": 1}
    assert o["latest_run"]["repo_url"] == "demo-repo"
    assert o["pending_approvals"] == 0
    assert o["eval"]["recall"] >= 0.8  # recorded day-6 fallback is strong


def test_overview_counts_pending_approvals(db: Path) -> None:
    from dilate_pipe import gate

    gate.request(db, action="open_pr", finding_id="F-0001")
    assert data.overview(db)["pending_approvals"] == 1
    gate.decide(db, data_overview_first_pending(db), "rejected", "tester")
    assert data.overview(db)["pending_approvals"] == 0


def data_overview_first_pending(db: Path) -> str:
    con = sqlite3.connect(str(db))
    try:
        return con.execute(
            "SELECT id FROM pending_approvals WHERE status='pending'"
        ).fetchone()[0]
    finally:
        con.close()


# -- findings + evidence ----------------------------------------------------

def _write_evidence(findings_dir: Path, fid: str = "F-0001") -> None:
    findings_dir.mkdir(exist_ok=True)
    (findings_dir / f"{fid}.json").write_text(json.dumps({
        "id": fid, "run_id": "RUN-X", "seam_ids": ["SEAM-py-0001"],
        "klass": "expiry", "title": "t", "t_baseline": "T0", "t_warped": "T1",
        "divergence": "d", "severity": "high", "confidence": 0.9,
        "human_status": "unreviewed",
    }), encoding="utf-8")
    (findings_dir / f"{fid}.evidence.json").write_text(json.dumps({
        "schema": "dilate.evidence/1",
        "finding_id": fid,
        "run_pair": f"M-0001-{fid.lower()}",
        "hypothesis_id": "HYP-0001",
        "diff": {
            "total_charged_cents": {"baseline": 4900, "warped": 0},
            "same_field": {"baseline": 7, "warped": 7},
        },
        "runs": [
            {"label": "baseline", "effective_instant": "T0",
             "clock_mode": "real", "exit_code": 0,
             "snapshot": {"clock_now": "T0"}},
            {"label": "warped", "effective_instant": "T1",
             "clock_mode": "fixed", "exit_code": 0,
             "snapshot": {"clock_now": "T1"}},
        ],
    }), encoding="utf-8")


def test_list_findings_flags_missing_evidence(db: Path, tmp_path: Path) -> None:
    fd = tmp_path / "findings"
    _write_evidence(fd)
    items = data.list_findings(db, fd)
    assert len(items) == 1
    assert items[0]["has_evidence"] is True
    orphan = dict(items[0], id="F-9999")
    del orphan["has_evidence"]
    ledger.record_finding(db, orphan)
    items = {f["id"]: f for f in data.list_findings(db, fd)}
    assert items["F-9999"]["has_evidence"] is False


def test_get_finding_builds_diff_table(db: Path, tmp_path: Path) -> None:
    fd = tmp_path / "findings"
    _write_evidence(fd)
    got = data.get_finding("F-0001", fd)
    assert got is not None
    fields = {r["field"]: r for r in got["evidence"]["diff_fields"]}
    assert fields["total_charged_cents"]["changed"] is True
    assert fields["same_field"]["changed"] is False
    modes = [r["clock_mode"] for r in got["evidence"]["runs"]]
    assert modes == ["real", "fixed"]
    assert got["evidence"]["hypothesis_id"] == "HYP-0001"


def test_get_finding_none_for_unknown(db: Path, tmp_path: Path) -> None:
    assert data.get_finding("F-4040", tmp_path / "findings") is None


# -- seam map ----------------------------------------------------------------

def test_seam_map_reads_scout_artifact(tmp_path: Path) -> None:
    sp = tmp_path / "seams.json"
    sp.write_text(json.dumps({
        "schema": "dilate.seams/1", "repo": "fixtures",
        "seams": [
            {"seam_id": "SEAM-py-0001", "kind": "expiry", "lang": "py",
             "path": "a.py", "line": 3, "symbol": "f", "snippet": "x"},
            {"seam_id": "SEAM-py-0002", "kind": "tz_naive", "lang": "py",
             "path": "b.py", "line": 8, "symbol": "", "snippet": "y"},
            {"seam_id": "SEAM-js-0003", "kind": "expiry", "lang": "js",
             "path": "c.js", "line": 1, "symbol": "", "snippet": "z"},
        ],
    }), encoding="utf-8")
    m = data.seam_map(sp)
    assert m["available"] and m["total"] == 3
    assert m["by_kind"] == {"expiry": 2, "tz_naive": 1}
    assert m["by_lang"] == {"py": 2, "js": 1}
    assert m["hottest_files"][0] == {"path": "a.py", "seams": 1}


def test_seam_map_degrades_when_artifact_missing(tmp_path: Path) -> None:
    m = data.seam_map(tmp_path / "nope.json")
    assert m["available"] is False and m["seams"] == []


# -- cost dashboard ----------------------------------------------------------

def test_cost_dashboard_is_deterministic_and_positive(db: Path) -> None:
    a, b = data.cost_dashboard(db), data.cost_dashboard(db)
    assert a == b  # same ledger -> same numbers (no wall-clock in the math)
    assert a["counts"] == {"runs": 1, "hypotheses": 1,
                           "missions": 1, "findings": 1}
    total = sum(s["tokens"] for s in a["stages"])
    assert a["total_tokens"] == total > 0
    assert abs(a["total_cost_usd"]
               - round(total / 1000 * a["price_per_1k_tokens"], 4)) < 1e-6
    assert abs(sum(s["share_pct"] for s in a["stages"]) - 100.0) < 0.5


def test_eval_status_prefers_live_artifact(tmp_path: Path) -> None:
    art = tmp_path / "artifacts"
    art.mkdir()
    (art / "eval-day6.json").write_text(json.dumps(
        {"recall": 0.9, "hits": 9, "total_bombs": 10,
         "false_headlines": [{"id": "X"}], "pass": True}), encoding="utf-8")
    ev = data.eval_status(art)
    assert ev["source"] == str(art / "eval-day6.json").replace("\\", "/") \
        or "eval-day6" in ev["source"]
    assert ev["false_headlines"] == 1
