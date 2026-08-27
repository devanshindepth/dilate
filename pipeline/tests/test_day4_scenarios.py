"""Day-4 warp scenarios: one executed-differential test per bug class.

Tasks 14-18 (docs/PLAN.md). Each test pins its class's fixture + boundary
instants and asserts the exact observable divergence the scenario must
produce. These run against FAKE exec results (pure logic, no docker) and so
pin down the *scenario contracts*; scripts/run_day4_pipeline.py proves them
live against real containers.

Shim contract these scenarios rely on (sandbox/shims/sitecustomize.py):
- datetime.now(tz) returns the warped instant rendered in `tz` — tz-aware
  reads follow real zone rules, so DST-fold probes work;
- naive datetime.now() returns the EPOCH'S OWN wall representation — wall
  rendering is pinned by the epoch string itself, never by container TZ.
"""

from __future__ import annotations

import json

import pytest
from dilate_pipe import harness, warper

from pipe_helpers import load_fixture_hypotheses


# --------------------------------------------------------------------------
# Scenario scaffolding: a spy run_driver that simulates the shim faithfully.
# --------------------------------------------------------------------------

def _shim_banner(epoch_env: str | None) -> str:
    if not epoch_env:
        return ""
    return f"[dilate-shim] ACTIVE epoch={epoch_env} mode=fixed rate=1"


def _spy_driver(simulate):
    """Build an exec_driver stub; `simulate(plan_env)` -> snapshot dict."""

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


def _run_scenario(manifest, instants, snapshots_by_instant,
                  baseline_snapshot, missions_dir=None):
    """Run baseline+warped for each instant; return {instant: RunPair}."""
    pairs = {}
    baseline = warper.cached_baseline(lambda: baseline_snapshot)
    for instant in instants:
        pairs[instant] = warper.run_pair(
            manifest=manifest,
            boundary_instant=instant,
            baseline_snapshot_fn=baseline,
            exec_driver=_spy_driver(
                lambda epoch, _i=instant: (
                    snapshots_by_instant[_i]
                    if epoch else baseline_snapshot
                )
            ),
            missions_dir=missions_dir,
        )
    return pairs


# --------------------------------------------------------------------------
# Task 14 — dst_arith across spring-forward (fixtures/py-dst)
# --------------------------------------------------------------------------

DST_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0003",
    "hypothesis_id": "HYP-0003",
    "klass": "dst_arith",
    "claim": "timedelta(days=1) on tz-aware datetimes crosses the fold",
    "seam_ids": ["SEAM-py-0002"],
    "boundary_instants": [
        "2026-03-07T09:00:00[America/New_York]",
        "2026-03-08T09:00:00[America/New_York]",
    ],
    "priority": 0.85,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-dst",
    "driver_cmd": ["python", "driver.py"],
}


def test_dst_arith_spring_forward_diverges():
    # Sat Mar 7 anchor: +24h crosses the fold -> Sunday meeting at 10:00 local.
    before = {
        "clock_now": "2026-03-07T14:00:00+00:00",
        "anchor_local": "2026-03-07T09:00:00-05:00",
        "next_local_hour": 10, "next_on_time": False,
        "probe": {"is_dst": False, "offset_hours": -5.0},
    }
    # Sun Mar 8 anchor: +24h stays inside EDT — clean walk.
    after = {
        "clock_now": "2026-03-08T13:00:00+00:00",
        "anchor_local": "2026-03-08T09:00:00-04:00",
        "next_local_hour": 9, "next_on_time": True,
        "probe": {"is_dst": True, "offset_hours": -4.0},
    }
    pairs = _run_scenario(
        DST_MANIFEST, DST_MANIFEST["boundary_instants"],
        {DST_MANIFEST["boundary_instants"][0]: before,
         DST_MANIFEST["boundary_instants"][1]: after},
        # Real drivers emit the full schema every run — baseline included.
        baseline_snapshot={
            "clock_now": "2026-08-24T10:00:00+00:00",
            "next_local_hour": 9, "next_on_time": True,
            "probe": {"is_dst": False, "offset_hours": -5.0},
        },
    )
    folded, clean = pairs.values()
    # Across the fold: meeting lands at 10:00 local — late, not on time.
    assert folded.diverged is True
    assert folded.diff["next_on_time"] == {"baseline": True, "warped": False}
    assert folded.runs[1].env_used["TZ"] == "America/New_York"
    # On the fold date itself the walk is clean, but the clock now sits in
    # EDT — probe.is_dst flips True there, and on_time stays out of the diff.
    assert clean.diff["probe"]["warped"]["is_dst"] is True
    assert "next_on_time" not in clean.diff


def test_dst_scenario_is_wired_to_its_named_fixture():
    hyp = next(h for h in load_fixture_hypotheses()
               if h["hyp_id"] == DST_MANIFEST["hypothesis_id"])
    assert hyp["fixture"] == "fixtures/py-dst"
    assert hyp["klass"] == "dst_arith"
    assert len(hyp["boundary_instants"]) >= 2


# --------------------------------------------------------------------------
# Task 15 — tz_naive business-cutoff crossing (fixtures/py-tznaive)
# --------------------------------------------------------------------------

TZ_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0004",
    "hypothesis_id": "HYP-0004",
    "klass": "tz_naive",
    "claim": "naive now() mislabeled as UTC rides the business-day cutoff",
    "seam_ids": ["SEAM-py-0001", "SEAM-py-0002"],
    "boundary_instants": [
        "2027-01-15T06:15:00+00:00",
        "2027-01-15T05:45:00+00:00",
    ],
    "priority": 0.75,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-tznaive",
    "driver_cmd": ["python", "driver.py"],
}


def test_tz_naive_cutoff_crossing_diverges():
    after_cutoff = {
        "clock_now": "2027-01-15T06:15:00+00:00",
        "stamped_at": "2027-01-15T06:15:00",
        "stamped_utc": "2027-01-15T06:15:00Z",
        "stamp_hour": 6, "stamp_date": "2027-01-15",
        "night_batch": False,
    }
    before_cutoff = {
        "clock_now": "2027-01-15T05:45:00+00:00",
        "stamped_at": "2027-01-15T05:45:00",
        "stamped_utc": "2027-01-15T05:45:00Z",
        "stamp_hour": 5, "stamp_date": "2027-01-15",
        "night_batch": True,
    }
    pairs = _run_scenario(
        TZ_MANIFEST, TZ_MANIFEST["boundary_instants"],
        {TZ_MANIFEST["boundary_instants"][0]: after_cutoff,
         TZ_MANIFEST["boundary_instants"][1]: before_cutoff},
        baseline_snapshot={
            "clock_now": "2026-08-24T10:00:00+00:00",
            "stamped_at": "2026-08-24T10:00:00",
            "stamped_utc": "2026-08-24T10:00:00Z",
            "stamp_hour": 10, "stamp_date": "2026-08-24",
            "night_batch": False,
        },
    )
    passed, night = pairs.values()
    # The batch decision rides the naive cutoff: it does NOT move at 06:15Z
    # (cutoff already passed, same side as baseline)…
    assert passed.diverged is True          # stamps carry the run date
    assert "night_batch" not in passed.diff  # …but the decision is unchanged
    # …and flips when the clock steps back across 06:00Z.
    assert night.diff["night_batch"] == {"baseline": False, "warped": True}
    assert night.diff["stamped_utc"]["baseline"] != \
        night.diff["stamped_utc"]["warped"]


# --------------------------------------------------------------------------
# Task 16 — calendar_math month-end clamp (fixtures/py-calendar)
# --------------------------------------------------------------------------

CAL_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0005",
    "hypothesis_id": "HYP-0005",
    "klass": "calendar_math",
    "claim": ".replace(month=+1) clamps Jan 31 into Feb 28 silently",
    "seam_ids": ["SEAM-py-0003", "SEAM-py-0004"],
    "boundary_instants": [
        "2027-01-31T12:00:00+00:00",
        "2027-02-01T12:00:00+00:00",
    ],
    "priority": 0.8,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-calendar",
    "driver_cmd": ["python", "driver.py"],
}


def test_calendar_math_month_end_clamp_diverges():
    jan31 = {
        "clock_now": "2027-01-31T12:00:00",
        "clock_today": "2027-01-31",
        "next_invoice_date": "2027-02-28",
        "next_invoice_month": 2,
        "cycle_day_preserved": False, "clamp_applied": True,
        "amount_due_cents": 4900,
    }
    feb01 = {
        "clock_now": "2027-02-01T12:00:00",
        "clock_today": "2027-02-01",
        "next_invoice_date": "2027-03-01",
        "next_invoice_month": 3,
        "cycle_day_preserved": True, "clamp_applied": False,
        "amount_due_cents": 4900,
    }
    pairs = _run_scenario(
        CAL_MANIFEST, CAL_MANIFEST["boundary_instants"],
        {CAL_MANIFEST["boundary_instants"][0]: jan31,
         CAL_MANIFEST["boundary_instants"][1]: feb01},
        baseline_snapshot={
            "clock_now": "2026-08-24T10:00:00",
            "clock_today": "2026-08-24",
            "next_invoice_date": "2026-09-24",
            "next_invoice_month": 9,
            "cycle_day_preserved": True, "clamp_applied": False,
            "amount_due_cents": 4900,
        },
    )
    clamped, normal = pairs.values()
    # Jan-31 warp: the clamp silently slides the invoice into Feb 28 —
    # the same-day-next-month contract is broken at the boundary date.
    assert clamped.diverged is True
    assert clamped.diff["next_invoice_date"]["baseline"] == "2026-09-24"
    assert clamped.diff["cycle_day_preserved"] == \
        {"baseline": True, "warped": False}
    assert clamped.diff["clamp_applied"] == {"baseline": False, "warped": True}
    # Feb-1 warp (one day past the boundary): the same-day contract holds
    # again on the warped side — the clamp only bites ON the boundary date.
    # (Decision fields equal the baseline here, so they are absent from diff.)
    feb_snap = normal.runs[1].snapshot
    assert feb_snap["cycle_day_preserved"] is True
    assert feb_snap["clamp_applied"] is False
    assert feb_snap["next_invoice_date"] == "2027-03-01"


# --------------------------------------------------------------------------
# Task 17 — sched_drift across fall-back (fixtures/py-cron)
# --------------------------------------------------------------------------

CRON_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0006",
    "hypothesis_id": "HYP-0006",
    "klass": "sched_drift",
    "claim": "'0 2 * * *' evaluated in UTC drifts differently either side "
             "of the fold",
    "seam_ids": ["SEAM-py-0001"],
    "boundary_instants": [
        "2026-11-01T02:00:00+00:00",
        "2026-12-01T02:00:00+00:00",
    ],
    "priority": 0.7,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-cron",
    "driver_cmd": ["python", "driver.py"],
}


def test_sched_drift_fold_changes_fire_hour():
    edt_fire = {
        "clock_now": "2026-11-01T02:00:00+00:00",
        "fired_this_tick": True, "rows_written": 137,
        "utc_hour": 2, "ny_local_hour": 22, "drift_hours": 20,
    }
    est_fire = {
        "clock_now": "2026-12-01T02:00:00+00:00",
        "fired_this_tick": True, "rows_written": 137,
        "utc_hour": 2, "ny_local_hour": 21, "drift_hours": 19,
    }
    pairs = _run_scenario(
        CRON_MANIFEST, CRON_MANIFEST["boundary_instants"],
        {CRON_MANIFEST["boundary_instants"][0]: edt_fire,
         CRON_MANIFEST["boundary_instants"][1]: est_fire},
        baseline_snapshot={
            "clock_now": "2026-08-24T10:00:00+00:00",
            "fired_this_tick": False, "rows_written": 0,
            "utc_hour": 10, "ny_local_hour": 6, "drift_hours": 4,
        },
    )
    edt, est = pairs.values()
    # Same 02:00 UTC fire, either side of the fold: the New York wall hour
    # moves 22 (EDT) -> 21 (EST) vs baseline, and drift_hours follows it.
    assert edt.diverged is True
    assert edt.diff["ny_local_hour"] == {"baseline": 6, "warped": 22}
    assert edt.diff["drift_hours"] == {"baseline": 4, "warped": 20}
    assert est.diff["ny_local_hour"]["warped"] == 21
    assert est.diff["drift_hours"]["warped"] == 19
    # The cron string never changed; the fold moved the fire window.
    assert edt.diff.get("cron") is None
    assert est.runs[1].env_used["DILATE_EPOCH"].startswith("2026-12-01T02:00:00")


def test_off_peak_warp_does_not_fire_and_still_diverges_on_probe():
    off_peak = {
        "clock_now": "2026-11-01T06:30:00+00:00",
        "fired_this_tick": False, "rows_written": 0,
        "utc_hour": 6, "ny_local_hour": 2, "drift_hours": 0,
    }
    pair = warper.run_pair(
        manifest=CRON_MANIFEST,
        boundary_instant="2026-11-01T06:30:00+00:00",
        baseline_snapshot_fn=lambda: {"clock_now": "2026-08-24T10:00:00+00:00"},
        exec_driver=_spy_driver(lambda epoch: off_peak),
    )
    assert pair.diverged is True
    assert pair.diff["fired_this_tick"]["baseline"] is None or \
        pair.diff["fired_this_tick"]["baseline"] in (False,)


# --------------------------------------------------------------------------
# Task 18 — expiry regression pin (fixtures/py-expiry, day-3 scenario)
# --------------------------------------------------------------------------

EXPIRY_MANIFEST = {
    "schema": "dilate.mission-manifest/1",
    "mission_id": "M-0001",
    "hypothesis_id": "HYP-0001",
    "klass": "expiry",
    "claim": "is_active flips at HARDCODED_CUTOFF 2027-03-01T00:00:00",
    "seam_ids": ["SEAM-py-0004", "SEAM-py-0005"],
    "boundary_instants": [
        "2027-02-28T23:59:59+00:00",
        "2027-03-01T00:00:01+00:00",
    ],
    "priority": 0.9,
    "image": "dilate/base:latest",
    "workspace": "/workspace",
    "repo_hostpath": "D:/coding/dilate/fixtures/py-expiry",
    "driver_cmd": ["python", "driver.py"],
}


def test_expiry_cutoff_flips_within_one_second():
    just_before = {
        "clock_now": "2027-02-28T23:59:59",
        "active_flags": {"cust-002": True}, "total_charged_cents": 0,
    }
    just_after = {
        "clock_now": "2027-03-01T00:00:01",
        "active_flags": {"cust-002": False}, "total_charged_cents": 0,
    }
    pairs = _run_scenario(
        EXPIRY_MANIFEST, EXPIRY_MANIFEST["boundary_instants"],
        {EXPIRY_MANIFEST["boundary_instants"][0]: just_before,
         EXPIRY_MANIFEST["boundary_instants"][1]: just_after},
        baseline_snapshot={"clock_now": "2026-08-24T10:00:00",
                           "active_flags": {"cust-002": True},
                           "total_charged_cents": 0},
    )
    before, after = pairs.values()
    assert before.diverged is False
    assert after.diverged is True
    assert after.diff["active_flags"]["baseline"] == \
        {"cust-002": True}
    assert after.diff["active_flags"]["warped"] == {"cust-002": False}


# --------------------------------------------------------------------------
# All five classes wired to named fixtures (walk-before-run contract).
# --------------------------------------------------------------------------

def test_all_five_classes_have_hand_written_scenarios():
    hyps = load_fixture_hypotheses()
    by_klass = {h["klass"]: h for h in hyps}
    expected = {"expiry", "dst_arith", "tz_naive", "calendar_math",
                "sched_drift"}
    assert expected <= set(by_klass)
    for klass in sorted(expected):
        h = by_klass[klass]
        # day-6: the canonical scenario for a class may live in either
        # language; both are first-class pipeline targets now.
        assert h["fixture"].startswith(("fixtures/py-", "fixtures/js-")), klass
        assert h["driver_hint"] in ("python driver.py", "node driver.js")
        assert len(h["boundary_instants"]) >= 2


@pytest.mark.parametrize("manifest", [DST_MANIFEST, TZ_MANIFEST,
                                      CAL_MANIFEST, CRON_MANIFEST])
def test_day4_manifests_pass_rule2_gate_when_clock_is_dead(manifest):
    """Every new scenario still refuses to call a dead clock 'divergent'."""
    with pytest.raises(warper.InvalidClockError):
        warper.check_warped_clock(
            env={"DILATE_EPOCH": manifest["boundary_instants"][0]},
            stderr="",  # no ACTIVE banner → shim never activated
            snapshot={"clock_now": "2026-08-24T10:00:00"},  # clock didn't move
        )
