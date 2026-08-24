"""Tests for snapshot probes (Task 19): stdout / http / sqlite capture."""

from __future__ import annotations

import json

import pytest
from dilate_clock import snapshots


def _runner(stdout: str = "", exit: int = 0, stderr: str = "",
            calls: list | None = None):
    """Stub runner mirroring server.exec_cmd's result shape; records calls."""

    def run(mission_id: str, cmd: list[str]) -> dict:
        if calls is not None:
            calls.append({"mission_id": mission_id, "cmd": cmd})
        return {"exit": exit, "stdout": stdout, "stderr": stderr, "cmd": cmd}

    return run


# --------------------------------------------------------------------------
# stdout probe (the driver-dump pattern, generalized)
# --------------------------------------------------------------------------

def test_stdout_probe_captures_driver_json():
    snap = {"clock_now": "2026-03-07T09:00:00", "next_on_time": True}
    calls: list = []
    out = snapshots.take(
        "M-1", {"kind": "stdout", "cmd": ["python", "driver.py"]},
        runner=_runner(stdout="noise line\n" + json.dumps(snap), calls=calls),
    )
    assert out["probe"] == "stdout"
    assert out["payload"] == snap
    assert calls[0]["mission_id"] == "M-1"
    assert calls[0]["cmd"] == ["python", "driver.py"]


def test_stdout_probe_requires_cmd():
    with pytest.raises(snapshots.SnapshotError, match="cmd"):
        snapshots.take("M-1", {"kind": "stdout"}, runner=_runner())


def test_stdout_probe_fails_loud_on_nonzero_exit():
    with pytest.raises(snapshots.SnapshotError, match="failed"):
        snapshots.take("M-1", {"kind": "stdout", "cmd": ["python", "-c", "x"]},
                       runner=_runner(exit=3, stdout="", stderr="boom"))


def test_stdout_probe_fails_loud_without_json():
    with pytest.raises(snapshots.SnapshotError, match="no JSON"):
        snapshots.take("M-1", {"kind": "stdout", "cmd": ["cat", "/x"]},
                       runner=_runner(stdout="plain text only"))


# --------------------------------------------------------------------------
# http probe — issued from INSIDE the container via a python one-liner
# --------------------------------------------------------------------------

def test_http_probe_runs_urllib_inside_the_container():
    body = {"status": 200,
            "date_header": "Sat, 07 Mar 2026 14:00:00 GMT",
            "body": {"fire_hour": 22}}
    calls: list = []
    out = snapshots.take(
        "M-2", {"kind": "http", "url": "http://localhost:8080/schedule",
                "json_field": "fire_hour"},
        runner=_runner(stdout=json.dumps(body), calls=calls),
    )
    assert out["probe"] == "http"
    assert out["url"] == "http://localhost:8080/schedule"
    assert out["status"] == 200
    assert out["date_header"].startswith("Sat, 07 Mar 2026")
    assert out["field_value"] == 22
    # The GET must be executed by a python -c one-liner IN the mission.
    cmd = calls[0]["cmd"]
    assert cmd[0] == "python" and cmd[1] == "-c"
    assert "urllib" in cmd[2] and "localhost:8080" in cmd[2]


def test_http_probe_without_json_body_returns_text_tail():
    body = {"status": 204, "date_header": None, "body": ""}
    out = snapshots.take("M-2", {"kind": "http", "url": "http://x/health"},
                         runner=_runner(stdout=json.dumps(body)))
    assert out["status"] == 204
    assert "field_value" not in out


def test_http_probe_requires_url():
    with pytest.raises(snapshots.SnapshotError, match="url"):
        snapshots.take("M-2", {"kind": "http"}, runner=_runner())


# --------------------------------------------------------------------------
# sqlite probe — rows dumped from a DB inside the container
# --------------------------------------------------------------------------

def test_sqlite_probe_dumps_rows_with_columns():
    payload = {"columns": ["id", "fired_at"],
               "rows": [{"id": 1, "fired_at": "2026-11-01T02:00:00Z"},
                        {"id": 2, "fired_at": "2026-11-02T02:00:00Z"}]}
    out = snapshots.take(
        "M-3", {"kind": "sqlite", "db_path": "/state/jobs.db",
                "query": "SELECT id, fired_at FROM fires"},
        runner=_runner(stdout=json.dumps(payload)),
    )
    assert out["probe"] == "sqlite"
    assert out["db_path"] == "/state/jobs.db"
    assert out["query"] == "SELECT id, fired_at FROM fires"
    assert len(out["rows"]) == 2
    assert out["rows"][1]["fired_at"].startswith("2026-11-02")


def test_sqlite_probe_defaults_to_full_state_dump():
    calls: list = []
    snapshots.take("M-3", {"kind": "sqlite", "db_path": "/s.db"},
                   runner=_runner(stdout='{"columns":[],"rows":[]}', calls=calls))
    assert "SELECT * FROM state" in calls[0]["cmd"][2]


def test_sqlite_probe_requires_db_path():
    with pytest.raises(snapshots.SnapshotError, match="db_path"):
        snapshots.take("M-3", {"kind": "sqlite"}, runner=_runner())


# --------------------------------------------------------------------------
# General contract (rule 2: evidence attributable to a warped mission)
# --------------------------------------------------------------------------

def test_unknown_kind_is_rejected_with_supported_list():
    with pytest.raises(snapshots.SnapshotError, match="stdout.*http.*sqlite|supported"):
        snapshots.take("M-1", {"kind": "teleport"}, runner=_runner())


def test_snapshot_requires_mission_id():
    with pytest.raises(snapshots.SnapshotError, match="mission_id"):
        snapshots.take("", {"kind": "stdout", "cmd": ["x"]}, runner=_runner())


def test_take_many_runs_probes_in_order_and_aborts_on_first_failure():
    calls: list = []

    def flaky(mission_id: str, cmd: list[str]) -> dict:
        calls.append(cmd)
        if len(calls) == 2:
            return {"exit": 9, "stdout": "", "stderr": "mid-probe crash"}
        return {"exit": 0, "stdout": '{"ok":true}', "stderr": ""}

    specs = [{"kind": "stdout", "cmd": ["a"]},
             {"kind": "stdout", "cmd": ["b"]},
             {"kind": "stdout", "cmd": ["c"]}]
    with pytest.raises(snapshots.SnapshotError, match="failed"):
        snapshots.take_many("M-4", specs, runner=flaky)
    assert len(calls) == 2  # third probe never ran


def test_runner_must_return_mapping():
    with pytest.raises(snapshots.SnapshotError, match="mapping"):
        snapshots.take("M-1", {"kind": "stdout", "cmd": ["x"]},
                       runner=lambda **kw: "not a dict")  # type: ignore[assignment]
