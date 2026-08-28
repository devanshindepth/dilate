"""Approval gate (Rule 3) — the governance boundary in front of external actions.

Policy:
    auto    — writing dilate.report.md, ledger updates, anything inside the
              ephemeral sandbox. Runs immediately, no record needed.
    gated   — open_pr / comment / notify. Halt until a named human decides;
              the decision is recorded twice (pending_approvals queue + the
              permanent `approvals` audit table).
    blocked — anything outside the target repo's scope. Never runs, never
              askable; refusal is the whole feature.

The gate is deliberately dumb: it knows actions and decisions, not git or
SMTP. Callers pass the real work as a callable; `execute` either invokes it
or raises before any side effect can happen.
"""

from __future__ import annotations

import secrets
import sqlite3
from datetime import datetime, timezone

from . import ledger

# Exactly the actions the approvals/pending_approvals CHECK constraints accept.
GATED_ACTIONS = frozenset({"open_pr", "comment", "notify"})
AUTO_ACTIONS = frozenset({"write_report", "update_ledger", "run_in_sandbox"})


class GateError(RuntimeError):
    """Misuse of the gate (unknown/blocked action, double decision)."""


class ApprovalRequired(GateError):
    """A gated action was attempted with no human decision recorded yet."""


class ApprovalRefused(GateError):
    """A human looked at this action and said no."""


def classify(action: str) -> str:
    """Bucket an action: 'auto' | 'gated' | 'blocked'."""
    if action in AUTO_ACTIONS:
        return "auto"
    if action in GATED_ACTIONS:
        return "gated"
    return "blocked"  # unknown == out of scope (Rule 3, hard-block)


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def request(db_path: str | Path, action: str,
            finding_id: str | None = None) -> dict:
    """Open a pending approval for one gated action."""
    if classify(action) != "gated":
        raise GateError(f"action {action!r} is not gateable")
    aid = f"APR-{secrets.token_hex(4)}"
    with ledger.open_db(db_path) as con:
        con.execute(
            "INSERT INTO pending_approvals (id, finding_id, action,"
            " requested_at, status) VALUES (?, ?, ?, ?, 'pending')",
            (aid, finding_id, action, _now_iso()),
        )
    return {"approval_id": aid, "action": action, "status": "pending",
            "finding_id": finding_id}


def decide(db_path: str | Path, approval_id: str, decision: str,
           decided_by: str) -> None:
    """Record the human verdict on a pending approval.

    'approved' also appends the permanent `approvals` audit row that unlocks
    `execute`; 'rejected' records the refusal and keeps the gate shut forever
    for that request.
    """
    if decision not in {"approved", "rejected"}:
        raise GateError(f"decision must be 'approved'/'rejected', got {decision!r}")
    if not decided_by:
        raise GateError("a named human must decide (decided_by is required)")
    with ledger.open_db(db_path) as con:
        row = con.execute(
            "SELECT finding_id, action, status FROM pending_approvals"
            " WHERE id=?", (approval_id,)
        ).fetchone()
        if row is None:
            raise GateError(f"unknown approval request {approval_id!r}")
        finding_id, action, status = row
        if status != "pending":
            raise GateError(
                f"{approval_id} already decided ({status}) — double decisions refused")

        con.execute(
            "UPDATE pending_approvals SET status=?, decided_by=?, decided_at=?"
            " WHERE id=?",
            (decision, decided_by, _now_iso(), approval_id),
        )
        con.execute(
            "INSERT INTO approvals (id, finding_id, action, decided_by,"
            " decided_at, decision) VALUES (?, ?, ?, ?, ?, ?)",
            (f"{approval_id}-{decision[:1]}", finding_id, action,
             decided_by, _now_iso(), decision),
        )


def execute(db_path: str | Path, action: str, fn, **kw):
    """Run `fn` only if policy allows; otherwise raise BEFORE calling it.

    Auto actions run immediately. Gated actions require a prior approved
    decision for the same (action, finding). Blocked actions are refused even
    if someone tried to pre-record rows for them — they simply cannot be
    expressed in the schema.
    """
    kind = classify(action)
    if kind == "auto":
        return fn()
    if kind != "gated":
        raise GateError(
            f"BLOCKED by Dilate approval gate: {action!r} acts outside the "
            f"target repo scope (hard rule 3)")

    con = sqlite3.connect(str(db_path))
    try:
        row = con.execute(
            "SELECT decision FROM approvals WHERE action=? AND finding_id=?",
            (action, kw.get("finding_id")),
        ).fetchone()
    finally:
        con.close()
    if row is None:
        raise ApprovalRequired(
            f"action {action!r} requires recorded human approval — call "
            f"gate.request() first")
    if row[0] != "approved":
        raise ApprovalRefused(
            f"human decision for {action!r} was {row[0]!r} — gate stays shut")
    return fn()
