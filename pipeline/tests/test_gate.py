"""Task 22 — Approval gate (Rule 3): local report writing and sandbox work are
auto-allowed; open_pr / comment / notify require a RECORDED human decision;
anything outside the target repo is hard-blocked. Every gated decision lands
in the ledger's `approvals` table — the audit trail IS the feature.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dilate_pipe import gate, ledger  # noqa: E402

FINDING = {
    "id": "F-9001",
    "run_id": "RUN-T",
    "seam_ids": [],
    "klass": "expiry",
    "title": "t",
    "t_baseline": "2027-02-28T23:59:59+00:00",
    "t_warped": "2027-03-01T00:00:01+00:00",
    "divergence": "access flips",
}


@pytest.fixture()
def db(tmp_path: Path) -> Path:
    p = tmp_path / "gate.sqlite3"
    ledger.record_finding(p, FINDING)
    return p


# -- policy classification --------------------------------------------------

def test_policy_buckets_match_rule_3():
    assert gate.classify("write_report") == "auto"
    assert gate.classify("update_ledger") == "auto"
    assert gate.classify("run_in_sandbox") == "auto"
    for a in ("open_pr", "comment", "notify"):
        assert gate.classify(a) == "gated"
    assert gate.classify("email_the_cto") == "blocked"
    assert gate.classify("delete_prod_database") == "blocked"


def test_gated_actions_exactly_match_ledger_schema():
    """The gate's notion of external actions must equal what the approvals
    table can record — otherwise some decision could never be audited."""
    schema = (Path(__file__).resolve().parents[2] / "ledger" / "schema.sql"
              ).read_text(encoding="utf-8")
    check = next(line for line in schema.splitlines()
                 if "action" in line and "CHECK" in line)
    for a in gate.GATED_ACTIONS:
        assert f"'{a}'" in check


# -- auto path ---------------------------------------------------------------

def test_auto_actions_run_without_any_approval_row(db):
    calls = []
    out = gate.execute(db, "write_report", lambda: calls.append(1) or "md")
    assert out == "md" and len(calls) == 1
    con = sqlite3.connect(db)
    assert con.execute("SELECT COUNT(*) FROM pending_approvals").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0


# -- gated path ---------------------------------------------------------------

def test_gated_action_blocks_until_approved(db):
    with pytest.raises(gate.ApprovalRequired):
        gate.execute(db, "open_pr", lambda: pytest.fail("must not run"))


def test_request_then_approve_records_row_and_opens_gate(db):
    req = gate.request(db, "open_pr", finding_id="F-9001")
    assert req["status"] == "pending"

    gate.decide(db, req["approval_id"], "approved", decided_by="alice")

    ran = []
    gate.execute(db, "open_pr", lambda: ran.append(1), finding_id="F-9001")
    assert ran == [1]

    con = sqlite3.connect(db)
    row = con.execute(
        "SELECT finding_id, action, decided_by, decision FROM approvals"
    ).fetchone()
    assert row == ("F-9001", "open_pr", "alice", "approved")


def test_rejection_is_recorded_and_keeps_gate_shut(db):
    req = gate.request(db, "comment", finding_id="F-9001")
    gate.decide(db, req["approval_id"], "rejected", decided_by="bob")
    with pytest.raises(gate.ApprovalRefused):
        gate.execute(db, "comment", lambda: pytest.fail("must not run"),
                     finding_id="F-9001")
    con = sqlite3.connect(db)
    assert con.execute(
        "SELECT decision FROM approvals WHERE action='comment'"
    ).fetchone()[0] == "rejected"


def test_double_decision_refused(db):
    req = gate.request(db, "notify", finding_id="F-9001")
    gate.decide(db, req["approval_id"], "approved", decided_by="carol")
    with pytest.raises(gate.GateError):
        gate.decide(db, req["approval_id"], "rejected", decided_by="carol")


def test_approval_scoped_to_its_own_action(db):
    """An approved PR does not unlock commenting."""
    req = gate.request(db, "open_pr", finding_id="F-9001")
    gate.decide(db, req["approval_id"], "approved", decided_by="alice")
    with pytest.raises(gate.ApprovalRequired):
        gate.execute(db, "comment", lambda: None, finding_id="F-9001")


# -- blocked path -------------------------------------------------------------

def test_out_of_scope_action_is_hard_blocked_even_with_a_row(db):
    with pytest.raises(gate.GateError):
        gate.execute(db, "ssh_to_production", lambda: None)
