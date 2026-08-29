"""Tests for the Scribe report generator (Task 26)."""

from __future__ import annotations

import json

import pytest
from dilate_pipe import scribe

from pipe_helpers import apply_schema, write_json


def _evidence(diff, t_base="2026-08-24T10:00:00+00:00",
              t_warp="2027-03-01T00:00:01+00:00"):
    return {
        "schema": "dilate.evidence/1",
        "diff": diff,
        "runs": [
            {"label": "baseline", "effective_instant": t_base,
             "clock_mode": "real", "snapshot": {}},
            {"label": "warped", "effective_instant": t_warp,
             "clock_mode": "fixed", "snapshot": {}},
        ],
    }


def _finding(tmp_path, fid="F-0001", klass="expiry", sev="high",
             diff=None, seam_ids=("SEAM-py-0001",)):
    diff = diff or {"active_flags": {"baseline": True, "warped": False}}
    ev_path = write_json(
        tmp_path / "findings" / f"{fid}.evidence.json", _evidence(diff))
    finding = {
        "id": fid, "run_id": None, "seam_ids": list(seam_ids), "klass": klass,
        "title": f"{klass} bomb {fid}", "t_baseline": "2026-08-24T10:00:00Z",
        "t_warped": "2027-03-01T00:00:01Z",
        "divergence": "active_flags True -> False",
        "repro_cmd": f"docker run --rm repro-{fid}",
        "severity": sev, "confidence": 0.95,
        "reducer_evidence_path": str(ev_path),
        "human_status": "unreviewed",
    }
    write_json(tmp_path / "findings" / f"{fid}.json", finding)
    return finding


# ---------------------------------------------------------------------------
# Loading + Rule 1 enforcement
# ---------------------------------------------------------------------------

def test_load_findings_reads_sorted_dir(tmp_path):
    _finding(tmp_path, fid="F-0002")
    _finding(tmp_path, fid="F-0001")
    found = scribe.load_findings(tmp_path / "findings")
    assert [f["id"] for f in found] == ["F-0001", "F-0002"]


def test_headline_without_evidence_is_refused(tmp_path):
    f = _finding(tmp_path)
    (tmp_path / "findings" / "F-0001.evidence.json").unlink()
    with pytest.raises(scribe.ScribeError, match="Rule 1"):
        scribe.render_report([f])


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------

def test_report_carries_diff_repro_and_severity_order(tmp_path):
    hi = _finding(tmp_path, fid="F-0001", sev="high")
    lo = _finding(tmp_path, fid="F-0002", sev="low",
                  diff={"night_batch": {"baseline": False, "warped": True}})
    text = scribe.render_report([lo, hi])
    assert "2 executed finding" in text
    assert hi["title"] in text and lo["title"] in text
    assert "`active_flags`: True → False" in text
    assert "docker run --rm repro-F-0001" in text
    # high severity listed before low regardless of input order
    assert text.index("F-0001") < text.index("F-0002")


def test_report_states_no_static_suspicion(tmp_path):
    _finding(tmp_path)
    assert "No static-only suspicion" in \
        scribe.render_report(scribe.load_findings(tmp_path / "findings"))


# ---------------------------------------------------------------------------
# Ledger delta
# ---------------------------------------------------------------------------

def _seed_run(con, run_id, started, finished):
    con.execute(
        "INSERT INTO runs (id, repo_url, started_at, finished_at)"
        " VALUES (?, 'r', ?, ?)", (run_id, started, finished))


def _seed_finding(con, run_id, fid, seam_ids):
    con.execute(
        "INSERT INTO findings (id, run_id, seam_ids, klass, title,"
        " t_baseline, t_warped, divergence) VALUES"
        " (?, ?, ?, 'expiry', ?, 't', 't', 'd')",
        (fid, run_id, json.dumps(seam_ids), fid))


def test_ledger_delta_new_defused(tmp_path):
    db = tmp_path / "ledger.sqlite3"
    con = apply_schema(__import__("sqlite3").connect(str(db)))
    _seed_run(con, "RUN-A", "2026-08-20T10:00:00", "2026-08-20T11:00:00")
    _seed_finding(con, "RUN-A", "F-9001", ["SEAM-py-0001"])
    _seed_finding(con, "RUN-A", "F-9002", ["SEAM-py-0002"])
    _seed_run(con, "RUN-B", "2026-08-21T10:00:00", "2026-08-21T11:00:00")
    _seed_finding(con, "RUN-B", "F-9003", ["SEAM-py-0002"])
    _seed_finding(con, "RUN-B", "F-9004", ["SEAM-py-0009"])
    con.commit()
    con.close()

    delta = scribe.ledger_delta(db, current_run_id="RUN-B")
    assert [i["seam_ids"] for i in delta["new"]] == [["SEAM-py-0009"]]
    assert [i["seam_ids"] for i in delta["defused"]] == [["SEAM-py-0001"]]
    assert delta["regressed"] == []


def test_first_run_has_no_prior_baseline(tmp_path):
    db = tmp_path / "ledger.sqlite3"
    con = apply_schema(__import__("sqlite3").connect(str(db)))
    _seed_run(con, "RUN-A", "2026-08-20T10:00:00", "2026-08-20T11:00:00")
    _seed_finding(con, "RUN-A", "F-9001", ["SEAM-py-0001"])
    con.commit()
    con.close()
    delta = scribe.ledger_delta(db, current_run_id="RUN-A")
    assert not delta["has_prior"]
    assert not delta["defused"] and not delta["regressed"]


def test_write_report_end_to_end(tmp_path):
    _finding(tmp_path)
    db = tmp_path / "ledger.sqlite3"
    con = apply_schema(__import__("sqlite3").connect(str(db)))
    _seed_run(con, "RUN-A", "2026-08-20T10:00:00", "2026-08-20T11:00:00")
    _seed_finding(con, "RUN-A", "F-9001", ["SEAM-old-0001"])
    con.commit()
    con.close()

    out = scribe.write_report(
        tmp_path / "reports" / "dilate.report.md",
        tmp_path / "findings", db_path=db, current_run_id=None)
    text = out.read_text(encoding="utf-8")
    assert "# Dilate temporal report" in text
    assert "repro-F-0001" in text
