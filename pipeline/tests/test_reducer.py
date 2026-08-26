"""Tests for Reducer v0: divergent run-pair → findings/F-*.json."""

from __future__ import annotations

import json

import pytest
from dilate_pipe import reducer, warper

MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0001",
    "hypothesis_id": "HYP-0001",
    "klass": "expiry",
    "claim": "Subscription.is_active flips exactly at HARDCODED_CUTOFF",
    "seam_ids": ["SEAM-py-0004", "SEAM-py-0005"],
    "boundary_instants": ["2027-03-01T00:00:01+00:00"],
    "image": "dilate/base:latest",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-expiry",
    "driver_cmd": ["python", "driver.py"],
    "priority": 0.9,
}


def _diverged_pair() -> warper.RunPair:
    baseline = warper.RunRecord(
        label="baseline", effective_instant="2026-08-24T10:00:00", clock_mode="real",
        env_used={"DILATE_MISSION_ID": "M-0001"}, exit_code=0, stderr="",
        snapshot={"clock_now": "2026-08-24T10:00:00", "active_flags": {"cust-002": True}},
    )
    warped = warper.RunRecord(
        label="warped", effective_instant="2027-03-01T00:00:01+00:00", clock_mode="fixed",
        env_used={"DILATE_EPOCH": "2027-03-01T00:00:01+00:00"},
        exit_code=0, stderr="[dilate-shim] ACTIVE epoch=2027-03-01T00:00:01+00:00 mode=fixed rate=1",
        snapshot={"clock_now": "2027-03-01T00:00:01", "active_flags": {"cust-002": False}},
    )
    pair = warper.RunPair(
        run_id="M-0001-abc123", mission_id="M-0001", hypothesis_id="HYP-0001",
        boundary_instant="2027-03-01T00:00:01+00:00", runs=[baseline, warped],
    )
    pair.diff = {"active_flags": {"baseline": {"cust-002": True},
                                  "warped": {"cust-002": False}}}
    pair.diverged = True
    return pair


def _flat_pair() -> warper.RunPair:
    snap = {"clock_now": "x", "active_flags": {"cust-002": True}}
    a = warper.RunRecord("baseline", "t0", "real", {}, 0, "", snap)
    b = warper.RunRecord("warped", "t1", "fixed", {"DILATE_EPOCH": "t1"}, 0, "", dict(snap))
    pair = warper.RunPair("M-0001-def456", "M-0001", "HYP-0001", "t1", [a, b])
    pair.diff = {}
    pair.diverged = False
    return pair


def test_package_writes_finding_and_evidence(tmp_path):
    path = reducer.package_finding(_diverged_pair(), MANIFEST, tmp_path, run_id="RUN-X")
    finding = json.loads(path.read_text(encoding="utf-8"))

    assert finding["id"] == "F-0001"
    assert finding["klass"] == "expiry"
    assert finding["hypothesis_id"] == "HYP-0001"
    assert finding["seam_ids"] == ["SEAM-py-0004", "SEAM-py-0005"]
    assert finding["t_baseline"] == "2026-08-24T10:00:00"
    assert finding["t_warped"] == "2027-03-01T00:00:01+00:00"
    assert "active_flags" in finding["divergence"]
    assert finding["severity"] == "high"          # expiry default
    assert finding["confidence"] >= 0.9           # executed differential

    evidence = json.loads(
        (tmp_path / "F-0001.evidence.json").read_text(encoding="utf-8")
    )
    assert len(evidence["runs"]) == 2
    assert evidence["diff"]["active_flags"]["baseline"] != \
        evidence["diff"]["active_flags"]["warped"]


def test_refuses_undiverged_pair(tmp_path):
    with pytest.raises(ValueError, match="divergence"):
        reducer.package_finding(_flat_pair(), MANIFEST, tmp_path, run_id="RUN-X")


def test_ids_increment_per_findings_dir(tmp_path):
    p1 = reducer.package_finding(_diverged_pair(), MANIFEST, tmp_path, run_id="RUN-X")
    man2 = {**MANIFEST, "mission_id": "M-0002"}
    pair2 = _diverged_pair()
    pair2.mission_id = "M-0002"
    p2 = reducer.package_finding(pair2, man2, tmp_path, run_id="RUN-X")
    assert p1.name.startswith("F-0001")
    assert json.loads(p2.read_text(encoding="utf-8"))["id"] == "F-0002"


def test_repro_cmd_is_executable_docker_invocation(tmp_path):
    path = reducer.package_finding(_diverged_pair(), MANIFEST, tmp_path, run_id="RUN-X")
    cmd = json.loads(path.read_text(encoding="utf-8"))["repro_cmd"]
    assert cmd.startswith("docker run --rm")
    assert "dilate/base:latest" in cmd
    assert "FAKETIME=2027-03-01 00:00:01" in cmd   # frozen at the warped instant
    assert "python driver.py" in cmd


def test_severity_override(tmp_path):
    path = reducer.package_finding(_diverged_pair(), MANIFEST, tmp_path, run_id="RUN-X",
                                   severity="critical")
    assert json.loads(path.read_text(encoding="utf-8"))["severity"] == "critical"


def test_unclassified_klass_gets_medium_default(tmp_path):
    man = {**MANIFEST, "klass": ""}
    path = reducer.package_finding(_diverged_pair(), man, tmp_path, run_id="RUN-X")
    assert json.loads(path.read_text(encoding="utf-8"))["severity"] == "medium"


# --------------------------------------------------------------------------
# Day 4: repro commands must survive every instant syntax the warper accepts
# --------------------------------------------------------------------------

def test_repro_cmd_accepts_bracket_zone_instant(tmp_path):
    """The '[America/New_York]' wall-time syntax parses and pins IANA TZ."""
    pair = _diverged_pair()
    pair.boundary_instant = "2026-03-08T09:00:00[America/New_York]"
    path = reducer.package_finding(pair, MANIFEST, tmp_path, run_id="RUN-X")
    cmd = json.loads(path.read_text(encoding="utf-8"))["repro_cmd"]
    assert 'TZ=America/New_York' in cmd
    assert 'FAKETIME=2026-03-08 09:00:00' in cmd
    # 09:00 on the fold date is already EDT (spring-forward hit at 02:00).
    assert 'DILATE_EPOCH="2026-03-08T09:00:00-04:00"' in cmd


def test_repro_cmd_pins_posix_tz_for_bare_offset_instants(tmp_path):
    """A +HH:MM instant gets a POSIX TZ so libfaketime renders the same wall."""
    pair = _diverged_pair()
    pair.boundary_instant = "2027-01-15T05:45:00+00:00"
    path = reducer.package_finding(pair, MANIFEST, tmp_path, run_id="RUN-X")
    cmd = json.loads(path.read_text(encoding="utf-8"))["repro_cmd"]
    assert 'TZ=<+0000>0' in cmd
    assert 'FAKETIME=2027-01-15 05:45:00' in cmd
