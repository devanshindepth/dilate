"""Day-6 warp scenarios: JavaScript fixtures, executed-differential contracts.

Task 24 (docs/PLAN.md). Mirrors test_day4_scenarios.py but for the js-expiry
and js-tznaive fixtures: pure-logic pins over FAKE exec results; the live
proof is scripts/run_day6_pipeline.py against real containers.

JS shim contract these scenarios rely on (sandbox/shims/js_require.js):
- Date.now() and new Date() honor DILATE_EPOCH when the shim is preloaded;
- the shim writes an ACTIVE banner to stderr — the Warper's Rule-2 witness.
"""

from __future__ import annotations

import json

import pytest

from dilate_pipe import harness, warper

from pipe_helpers import load_fixture_hypotheses


# --------------------------------------------------------------------------
# Scenario scaffolding (same spy shape as day 4)
# --------------------------------------------------------------------------

def _shim_banner(epoch_env: str | None) -> str:
    if not epoch_env:
        return ""
    return f"[dilate-shim] ACTIVE epoch={epoch_env} mode=fixed rate=1"


def _spy_driver(simulate):
    def exec_driver(**kwargs):
        plan_env = kwargs.get("plan_env") or {}
        epoch = plan_env.get("DILATE_EPOCH")
        snap = simulate(epoch)
        return harness.DriverResult(
            exit_code=0,
            stdout=json.dumps(snap),
            stderr=_shim_banner(epoch),
            cmd=kwargs.get("cmd", []),
            snapshot=snap,
        )

    return exec_driver


def _run_scenario(manifest, instants, snapshots_by_instant, baseline_snapshot,
                  missions_dir=None):
    pairs = {}
    baseline = warper.cached_baseline(lambda: baseline_snapshot)
    for instant in instants:
        pairs[instant] = warper.run_pair(
            manifest=manifest,
            boundary_instant=instant,
            baseline_snapshot_fn=baseline,
            exec_driver=_spy_driver(
                lambda epoch, _i=instant: (
                    snapshots_by_instant[_i] if epoch else baseline_snapshot
                )
            ),
            missions_dir=missions_dir,
        )
    return pairs


# --------------------------------------------------------------------------
# Task 24a — JS expiry cutoff flip (fixtures/js-expiry)
# --------------------------------------------------------------------------

JS_EXPIRY_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0007",
    "hypothesis_id": "HYP-0007",
    "klass": "expiry",
    "claim": "isActive flips at HARDCODED_CUTOFF 2027-03-01T00:00:00Z",
    "seam_ids": ["SEAM-js-0003"],
    "boundary_instants": [
        "2027-02-28T23:59:59+00:00",
        "2027-03-01T00:00:01+00:00",
    ],
    "priority": 0.9,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/js-expiry",
    "driver_cmd": ["node", "driver.js"],
}


def test_js_expiry_cutoff_flips_within_one_second():
    just_before = {
        "clock_now": "2027-02-28T23:59:59.000Z",
        "active_flags": {"cust-001": True, "cust-002": True},
        "total_charged_cents": 4900,
    }
    just_after = {
        "clock_now": "2027-03-01T00:00:01.000Z",
        "active_flags": {"cust-001": False, "cust-002": False},
        "total_charged_cents": 0,
    }
    pairs = _run_scenario(
        JS_EXPIRY_MANIFEST, JS_EXPIRY_MANIFEST["boundary_instants"],
        {JS_EXPIRY_MANIFEST["boundary_instants"][0]: just_before,
         JS_EXPIRY_MANIFEST["boundary_instants"][1]: just_after},
        baseline_snapshot={"clock_now": "2026-08-24T14:00:00.000Z",
                           "active_flags": {"cust-001": True,
                                            "cust-002": True},
                           "total_charged_cents": 4900},
    )
    before, after = pairs.values()
    assert before.diverged is False
    assert after.diverged is True
    assert set(after.diff) == {"active_flags", "total_charged_cents"}
    assert after.diff["active_flags"]["warped"] == {
        "cust-001": False, "cust-002": False}


# --------------------------------------------------------------------------
# Task 24b — JS tz_naive night-batch cutoff crossing (fixtures/js-tznaive)
# --------------------------------------------------------------------------

JS_TZ_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0008",
    "hypothesis_id": "HYP-0008",
    "klass": "tz_naive",
    "claim": "night_batch rides the local-clock hour (<6 cutoff)",
    "seam_ids": ["SEAM-js-0006"],
    "boundary_instants": [
        "2027-01-15T06:15:00+00:00",
        "2027-01-15T05:45:00+00:00",
    ],
    "priority": 0.75,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/js-tznaive",
    "driver_cmd": ["node", "driver.js"],
}


def test_js_night_batch_cutoff_crossing():
    day = {"clock_now": "2027-01-15T06:15:00.000Z", "night_batch": False}
    night = {"clock_now": "2027-01-15T05:45:00.000Z", "night_batch": True}
    pairs = _run_scenario(
        JS_TZ_MANIFEST, JS_TZ_MANIFEST["boundary_instants"],
        {JS_TZ_MANIFEST["boundary_instants"][0]: day,
         JS_TZ_MANIFEST["boundary_instants"][1]: night},
        baseline_snapshot={"clock_now": "2026-08-24T14:00:00.000Z",
                           "night_batch": False},
    )
    _, crossed = pairs.values()
    assert crossed.diverged is True
    assert crossed.diff == {"night_batch": {"baseline": False,
                                            "warped": True}}


# --------------------------------------------------------------------------
# Hand-written file contract after migration (day-5 lesson applied)
# --------------------------------------------------------------------------

def test_hand_written_hypotheses_reference_live_seam_ids():
    """Seam IDs are per-scan-root: every referenced id must exist in the
    CURRENT unified fixtures/ seam map (guards against stale migrations)."""
    from dilate_pipe import cartographer

    hyps = load_fixture_hypotheses()
    seams = cartographer.load_seams(
        cartographer.Path(__file__).resolve().parents[2]
        / "artifacts" / "seams.json")
    cartographer.validate(hyps, seams)  # raises on dangling ids


def test_day6_js_scenarios_present_with_node_drivers():
    by_fixture = {h["fixture"]: h for h in load_fixture_hypotheses()}
    for fixture in ("fixtures/js-expiry", "fixtures/js-tznaive"):
        h = by_fixture[fixture]
        assert h["driver_hint"] == "node driver.js"
        assert len(h["boundary_instants"]) >= 2


@pytest.mark.parametrize("manifest", [JS_EXPIRY_MANIFEST, JS_TZ_MANIFEST])
def test_day6_manifests_pass_rule2_gate_when_clock_is_dead(manifest):
    with pytest.raises(warper.InvalidClockError):
        warper.check_warped_clock(
            env={"DILATE_EPOCH": manifest["boundary_instants"][0]},
            stderr="",
            snapshot={"clock_now": "2026-08-24T14:00:00"},
        )


def test_default_driver_follows_fixture_language(tmp_path):
    py = harness.build_manifest(
        tmp_path, {"hyp_id": "HYP-P001", "claim": "c", "klass": "expiry",
                   "fixture": "fixtures/py-expiry"}, mission_id="M-9001")
    js = harness.build_manifest(
        tmp_path, {"hyp_id": "HYP-J001", "claim": "c", "klass": "expiry",
                   "fixture": "fixtures/js-expiry"}, mission_id="M-9002")
    assert py["driver_cmd"] == ["python", "driver.py"]
    assert js["driver_cmd"] == ["node", "driver.js"]
