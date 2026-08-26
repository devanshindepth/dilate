"""Tests for Harness Builder v0 (mission manifests + sandboxed driver exec)."""

from __future__ import annotations

import json

import pytest
from dilate_clock.sandbox import ExecResult
from dilate_pipe import harness

HYP = {
    "hyp_id": "HYP-0001",
    "seam_ids": ["SEAM-py-0004", "SEAM-py-0005"],
    "claim": "is_active flips at the hardcoded cutoff",
    "boundary_instants": ["2027-02-28T23:59:59+00:00", "2027-03-01T00:00:01+00:00"],
    "priority": 0.9,
    "klass": "expiry",
    "fixture": "fixtures/py-expiry",
    "driver_hint": "python driver.py",
}


def test_build_manifest_writes_contract(tmp_path):
    m = harness.build_manifest(tmp_path, HYP, mission_id="M-0001")
    path = tmp_path / "M-0001" / "manifest.json"
    assert path.is_file()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw == m
    assert m["schema"] == "dilate.mission-manifest/1"
    assert m["mission_id"] == "M-0001"
    assert m["hypothesis_id"] == "HYP-0001"
    assert m["klass"] == "expiry"
    assert m["driver_cmd"] == ["python", "driver.py"]
    assert m["workspace"] == "/workspace"
    assert m["repo_hostpath"].replace("\\", "/").endswith("fixtures/py-expiry")


def test_manifest_ids_are_sanitized(tmp_path):
    with pytest.raises(ValueError):
        harness.build_manifest(tmp_path, HYP, mission_id="../evil")


def _fake_runner(stdout_obj: dict, stderr: str = "", exit_code: int = 0):
    def runner(**kwargs):
        return ExecResult(
            exit_code=exit_code,
            stdout=json.dumps(stdout_obj) if exit_code == 0 else "",
            stderr=stderr,
            cmd=kwargs.get("cmd", []),
        )

    calls = []

    def spy(**kwargs):
        calls.append(kwargs)
        return runner(**kwargs)

    spy.calls = calls  # type: ignore[attr-defined]
    return spy


def test_run_driver_passes_mission_env_and_parses_snapshot():
    snap = {"clock_now": "2026-08-24T10:00:00", "total_charged_cents": 4900}
    runner = _fake_runner(snap)
    out = harness.run_driver(
        image="dilate/base:latest",
        repo_hostpath="D:/coding/dilate/fixtures/py-expiry",
        cmd=["python", "driver.py"],
        mission_id="M-0001",
        plan_env=None,  # baseline: real clock
        runner=runner,
    )
    call = runner.calls[0]
    assert call["extra_env"]["DILATE_MISSION_ID"] == "M-0001"
    assert call["image"] == "dilate/base:latest"
    assert out.exit_code == 0
    assert out.snapshot == snap


def test_run_driver_warped_run_carries_plan_env():
    runner = _fake_runner({"clock_now": "2027-03-01T00:00:01"})
    plan_env = {"LD_PRELOAD": "/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1",
                "FAKETIME": "2027-03-01 00:00:01"}
    harness.run_driver(
        image="dilate/base:latest", repo_hostpath="x", cmd=["python", "driver.py"],
        mission_id="M-0002", plan_env=plan_env, runner=runner,
    )
    assert runner.calls[0]["plan_env"] == plan_env


def test_run_driver_rejects_unparsable_stdout():
    runner = _fake_runner({})
    runner.calls = []  # type: ignore[attr-defined]

    def bad_runner(**kwargs):
        return ExecResult(0, "Traceback-ish noise, no JSON", "", ["python"])

    with pytest.raises(harness.HarnessError):
        harness.run_driver(image="i", repo_hostpath="x", cmd=["python"],
                           mission_id="M-3", plan_env=None, runner=bad_runner)


def test_run_driver_fails_on_nonzero_exit():
    def failing(**kwargs):
        return ExecResult(42, "", "boom", ["python"])

    with pytest.raises(harness.HarnessError):
        harness.run_driver(image="i", repo_hostpath="x", cmd=["python"],
                           mission_id="M-3", plan_env=None, runner=failing)


def test_validate_env_baseline_needs_no_epoch_but_needs_mission_id():
    # A baseline run is fine without warp env, but never without a mission id.
    problems = harness.validate_env({}, warped=False)
    assert any("DILATE_MISSION_ID" in p for p in problems)
    assert harness.validate_env({"DILATE_MISSION_ID": "M-1"}, warped=False) == []


def test_validate_env_warped_requires_epoch_and_shim_banner():
    problems = harness.validate_env({"DILATE_MISSION_ID": "M-1"}, warped=True)
    assert any("DILATE_EPOCH" in p for p in problems)

    ok = harness.validate_env(
        {"DILATE_MISSION_ID": "M-1", "DILATE_EPOCH": "2027-03-01T00:00:01+00:00"},
        warped=True,
        stderr="[dilate-shim] ACTIVE epoch=2027-03-01T00:00:01+00:00 mode=fixed rate=1",
    )
    assert ok == []
    broken = harness.validate_env(
        {"DILATE_MISSION_ID": "M-1", "DILATE_EPOCH": "2027-03-01T00:00:01+00:00"},
        warped=True,
        stderr="",  # banner missing → shim did not activate
    )
    assert any("shim" in p.lower() for p in broken)


def test_load_hypotheses_roundtrip(tmp_path):
    f = tmp_path / "hypotheses.jsonl"
    f.write_text(json.dumps(HYP) + "\n" + json.dumps({**HYP, "hyp_id": "HYP-0002"}) + "\n",
                 encoding="utf-8")
    hyps = harness.load_hypotheses(f)
    assert [h["hyp_id"] for h in hyps] == ["HYP-0001", "HYP-0002"]
