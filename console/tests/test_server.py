"""Dilate Console — HTTP API tests.

The server is exercised through a real socket (ThreadingHTTPServer on an
ephemeral port). Mutations go through dilate_pipe.gate against throwaway
ledgers in tmp_path only — the repo's real ledger is never touched.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import urllib.request
from pathlib import Path

import pytest

CONSOLE_SRC = Path(__file__).resolve().parents[1]
REPO_ROOT = CONSOLE_SRC.parents[1]
sys.path.insert(0, str(CONSOLE_SRC / "src"))
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_console import data  # noqa: E402
from dilate_console.server import Ctx, make_handler  # noqa: E402
from dilate_pipe import gate, ledger  # noqa: E402

from test_data import FINDING, _write_evidence  # reuse the shape helpers


@pytest.fixture()
def ctx(tmp_path: Path) -> Ctx:
    db = tmp_path / "ledger.sqlite3"
    ledger.record_run_started(db, repo_url="demo-repo")
    ledger.record_finding(db, FINDING)
    findings_dir = tmp_path / "findings"
    _write_evidence(findings_dir)
    return Ctx(repo_root=tmp_path, db_path=db,
               findings_dir=findings_dir, artifacts_dir=tmp_path / "artifacts")


@pytest.fixture()
def base(ctx: Ctx):
    """Serve on an ephemeral localhost port; yield the base URL."""
    from http.server import ThreadingHTTPServer
    from threading import Thread

    index = "<html><body>console</body></html>"
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(ctx, index))
    t = Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{httpd.server_address[1]}"
    httpd.shutdown()
    httpd.server_close()


def get(url: str) -> tuple[int, dict]:
    try:
        with urllib.request.urlopen(url, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def post(url: str, body: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


# -- reads -------------------------------------------------------------------

def test_index_served(base: str) -> None:
    with urllib.request.urlopen(base + "/", timeout=5) as r:
        assert r.status == 200
        assert b"text/html" in r.headers.get("Content-Type", "").encode()


def test_all_read_routes(base: str) -> None:
    for path in ("/api/overview", "/api/findings", "/api/seams",
                 "/api/costs", "/api/eval", "/api/approvals"):
        status, body = get(base + path)
        assert status == 200 and isinstance(body, dict), path


def test_finding_detail_and_404(base: str) -> None:
    status, f = get(base + "/api/finding?id=F-0001")
    assert status == 200 and f["id"] == "F-0001"
    assert f["evidence"]["diff_fields"]
    status, body = get(base + "/api/finding?id=F-9999")
    assert status == 404 and "error" in body


def test_malformed_finding_id_rejected(base: str) -> None:
    for bad in ("F-1", "../etc/passwd", "F-0001; DROP"):
        status, _ = get(base + "/api/finding?id=" + bad.replace(" ", "%20"))
        assert status == 400, bad


# -- gate mutations ----------------------------------------------------------

def test_gate_request_then_decide_roundtrip(base: str) -> None:
    status, req = post(base + "/api/gate/request",
                       {"action": "open_pr", "finding_id": "F-0001"})
    assert status == 200 and req["status"] == "pending"
    aid = req["approval_id"]

    # decide requires a named human
    status, err = post(base + "/api/gate/decide",
                       {"approval_id": aid, "decision": "approved"})
    assert status == 400 and "decided_by" in err["error"]

    status, ok = post(base + "/api/gate/decide",
                      {"approval_id": aid, "decision": "approved",
                       "decided_by": "alice"})
    assert status == 200 and ok["ok"] is True

    # the permanent audit trail is visible through the listing API
    _, listing = get(base + "/api/approvals")
    row = next(a for a in listing["audit"] if a["decided_by"] == "alice")
    assert (row["action"], row["decision"]) == ("open_pr", "approved")


def test_gate_double_decision_refused(base: str) -> None:
    _, req = post(base + "/api/gate/request", {"action": "comment"})
    _, _ = post(base + "/api/gate/decide", {"approval_id": req["approval_id"],
                                            "decision": "rejected",
                                            "decided_by": "bob"})
    status, err = post(base + "/api/gate/decide",
                       {"approval_id": req["approval_id"],
                        "decision": "approved", "decided_by": "bob"})
    assert status == 409 and "already decided" in err["error"]


def test_gate_rejects_non_gated_actions(base: str) -> None:
    for action in ("write_report", "delete_prod", ""):
        status, err = post(base + "/api/gate/request", {"action": action})
        assert status == 400, action


def test_approvals_listing_reflects_state(base: str) -> None:
    _, req = post(base + "/api/gate/request",
                  {"action": "notify", "finding_id": "F-0001"})
    _, listing = get(base + "/api/approvals")
    pending_ids = {p["id"] for p in listing["pending"]}
    assert req["approval_id"] in pending_ids
    post(base + "/api/gate/decide", {"approval_id": req["approval_id"],
                                     "decision": "rejected",
                                     "decided_by": "carol"})
    _, listing = get(base + "/api/approvals")
    row = next(p for p in listing["pending"] if p["id"] == req["approval_id"])
    assert row["status"] == "rejected"
    assert any(a["decided_by"] == "carol" and a["decision"] == "rejected"
               for a in listing["audit"])
