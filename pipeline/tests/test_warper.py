"""Tests for the Warper core (baseline T0 + warped T′ differential runs)."""

from __future__ import annotations

import json

import pytest
from dilate_clock.sandbox import ExecResult
from dilate_pipe import warper

MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0001",
    "hypothesis_id": "HYP-0001",
    "klass": "expiry",
    "claim": "is_active flips at the hardcoded cutoff",
    "seam_ids": ["SEAM-py-0004", "SEAM-py-0005"],
    "boundary_instants": ["2027-02-28T23:59:59+00:00", "2027-03-01T00:00:01+00:00"],
    "priority": 0.9,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-expiry",
    "driver_cmd": ["python", "driver.py"],
}


def _snap(clock: str, **extra):
    d = {"clock_now": clock}
    d.update(extra)
    return d


def _fake_exec(snapshot: dict, stderr: str = "", exit_code: int = 0):
    """Stub standing in for harness.run_driver; records the plan_env it got.

    Simulates a healthy shim: emits the ACTIVE banner naming the epoch from the
    plan env it was handed, exactly like sandbox/shims/sitecustomize.py does.
    """

    class Spy:
        def __init__(self):
            self.calls: list[dict] = []

        def __call__(self, **kwargs):
            self.calls.append(kwargs)
            plan_env = kwargs.get("plan_env") or {}
            banner = (stderr or "")
            if plan_env.get("DILATE_EPOCH"):
                if not banner:
                    banner = (f"[dilate-shim] ACTIVE epoch={plan_env['DILATE_EPOCH']} "
                              f"mode={plan_env.get('DILATE_MODE', 'fixed')} rate=1")
            return warper.harness.DriverResult(
                exit_code=exit_code,
                stdout=json.dumps(snapshot),
                stderr=banner,
                cmd=kwargs.get("cmd", []),
                snapshot=snapshot if exit_code == 0 else {},
            )

    return Spy()


def test_run_pair_baseline_then_boundary():
    baseline_snap = _snap("2026-08-24T10:00:00", active_flags={"cust-002": True},
                          total_charged_cents=0)
    warped_snap = _snap("2027-03-01T00:00:01", active_flags={"cust-002": False},
                        total_charged_cents=0)
    spy = _fake_exec(warped_snap)

    pair = warper.run_pair(
        manifest=MANIFEST, boundary_instant="2027-03-01T00:00:01+00:00",
        baseline_snapshot_fn=lambda: baseline_snap, exec_driver=spy,
    )

    assert [c.label for c in pair.runs] == ["baseline", "warped"]
    # baseline must NOT carry warp env; warped must carry the frozen epoch
    assert "DILATE_EPOCH" not in pair.runs[0].env_used
    assert pair.runs[1].env_used["DILATE_EPOCH"] == "2027-03-01T00:00:01+00:00"
    assert pair.runs[1].clock_mode == "fixed"  # ClockPlan vocabulary: fixed|flow
    assert pair.diverged is True  # active_flags flipped


def test_baseline_reused_across_boundaries():
    calls = []

    def counting_baseline():
        calls.append(1)
        return _snap("2026-08-24T10:00:00")

    cached = warper.cached_baseline(counting_baseline)
    for instant in MANIFEST["boundary_instants"]:
        warper.run_pair(MANIFEST, instant, baseline_snapshot_fn=cached,
                        exec_driver=_fake_exec(_snap(instant.split("+")[0])))
    assert len(calls) == 1


def test_warped_run_with_dead_clock_is_invalid_not_divergent():
    """Shim failed to activate → INVALID_CLOCK, never a finding."""
    with pytest.raises(warper.InvalidClockError):
        warper.check_warped_clock(
            env={"DILATE_EPOCH": "2027-03-01T00:00:01+00:00"},
            stderr="",  # no ACTIVE banner
            snapshot=_snap("2026-08-24T10:00:00"),  # clock did not move either
        )


def test_check_warped_clock_passes_when_banner_and_clock_agree():
    problems = warper.check_warped_clock(
        env={"DILATE_EPOCH": "2027-03-01T00:00:01+00:00"},
        stderr="[dilate-shim] ACTIVE epoch=2027-03-01T00:00:01+00:00 mode=fixed rate=1",
        snapshot=_snap("2027-03-01T00:00:01"),
    )
    assert problems == []


def test_diff_snapshots_reports_changed_fields():
    a = {"active_flags": {"cust-001": True}, "total_charged_cents": 0,
         "charges": [], "clock_now": "t0"}
    b = {"active_flags": {"cust-001": True}, "total_charged_cents": 4900,
         "charges": [{"customer": "cust-002"}], "clock_now": "t1"}
    diff = warper.diff_snapshots(a, b)
    assert diff == {
        "total_charged_cents": {"baseline": 0, "warped": 4900},
        "charges": {"baseline": [], "warped": [{"customer": "cust-002"}]},
    }


def test_diff_ignores_volatile_keys():
    a, b = {"clock_now": "a", "run_id": 1}, {"clock_now": "b", "run_id": 2}
    assert warper.diff_snapshots(a, b) == {}


def test_run_pair_writes_runs_json(tmp_path):
    pair = warper.run_pair(
        MANIFEST, "2027-03-01T00:00:01+00:00",
        baseline_snapshot_fn=lambda: _snap("2026-08-24T10:00:00"),
        exec_driver=_fake_exec(_snap("2027-03-01T00:00:01")),
        missions_dir=tmp_path,
    )
    path = tmp_path / "M-0001" / "runs" / f"{pair.run_id}.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["mission_id"] == "M-0001"
    assert raw["boundary_instant"] == "2027-03-01T00:00:01+00:00"
    assert len(raw["runs"]) == 2
