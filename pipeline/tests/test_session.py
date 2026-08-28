"""Task 23 — session persistence: kill mid-run, resume, ledger intact.

The orchestrator persists a tiny run-state file after EVERY completed mission;
on restart it rebuilds its to-do list from disk instead of redoing finished
work. Tests drive the REAL pipeline modules (harness/warper/reducer/ledger)
with injected fake drivers, so the resume contract is proven without docker.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dilate_pipe import harness, orchestrator, session  # noqa: E402
from dilate_pipe import cartographer as cart  # noqa: E402
from dilate_pipe import ledger  # noqa: E402

from pipe_helpers import write_json  # noqa: E402


# ---------------------------------------------------------------------------
# session.py — the durable run-state file
# ---------------------------------------------------------------------------

def test_load_missing_file_is_fresh(tmp_path: Path):
    st = session.load(tmp_path / "nope.json")
    assert st["completed_missions"] == [] and st["run_id"] is None


def test_save_then_load_roundtrip(tmp_path: Path):
    p = tmp_path / "state.json"
    session.save(p, {"run_id": "RUN-X", "completed_missions": ["M-0001"]})
    st = session.load(p)
    assert st["run_id"] == "RUN-X"
    assert st["completed_missions"] == ["M-0001"]


def test_mark_done_is_crash_safe_and_idempotent(tmp_path: Path):
    p = tmp_path / "state.json"
    session.mark_mission_done(p, "M-0001")
    session.mark_mission_done(p, "M-0001")  # double-mark must not corrupt
    session.mark_mission_done(p, "M-0002")
    assert session.load(p)["completed_missions"] == ["M-0001", "M-0002"]


def test_pending_excludes_completed_in_order():
    st = {"completed_missions": ["M-0002"]}
    assert session.pending(["M-0001", "M-0002", "M-0003"], st) == \
        ["M-0001", "M-0003"]
    assert session.pending(["M-0002"], st) == []


# ---------------------------------------------------------------------------
# Offline pipeline rig: real modules, fake drivers
# ---------------------------------------------------------------------------

SEAMS = {"seams": [
    {"seam_id": "SEAM-py-0001", "kind": "expiry", "lang": "py",
     "path": "src/billing/renewal.py", "line": 10,
     "symbol": "Subscription.is_active", "snippet": "paid_until > CUTOFF"},
]}


def _hyps():
    base = {
        "seam_ids": ["SEAM-py-0001"],
        "klass": "expiry",
        "fixture": "fixtures/py-fake",
        "driver_hint": "python driver.py",
        "priority": 0.9,
    }
    return [
        {**base, "hyp_id": "HYP-T001",
         "claim": "access flips at cutoff (mission one)",
         "boundary_instants": ["2027-02-28T23:59:59+00:00",
                               "2027-03-01T00:00:01+00:00"]},
        {**base, "hyp_id": "HYP-T002",
         "claim": "renewal window flips at cutoff (mission two)",
         "boundary_instants": ["2028-02-28T23:59:59+00:00",
                               "2028-03-01T00:00:01+00:00"]},
    ]


BASELINE_SNAP = {"clock_now": "2026-08-24T10:00:00", "access": "granted",
                 "charges": 0}


class FakeExec:
    """Stands in for harness.run_driver: deterministic warped snapshots."""

    def __init__(self, boom_on_mission: str | None = None):
        self.calls: list[str] = []          # mission ids actually executed
        self.boom_on = boom_on_mission

    def __call__(self, image, repo_hostpath, cmd, mission_id, plan_env,
                 timeout_s=120, **_):
        if self.boom_on and mission_id.startswith(self.boom_on):
            raise RuntimeError("simulated crash mid-run")
        self.calls.append(mission_id)
        if plan_env is None:                # baseline (real clock)
            snap = dict(BASELINE_SNAP)
            return harness.DriverResult(0, json.dumps(snap), "", cmd, snap)
        # Warped: prove the virtual clock, then diverge on `access`.
        epoch = plan_env["DILATE_EPOCH"]
        wall = epoch.replace("+00:00", "")[:19]
        snap = {"clock_now": wall, "access": "REVOKED", "charges": 1}
        return harness.DriverResult(
            0, json.dumps(snap), "[dilate-shim] ACTIVE\n", cmd, snap)


@pytest.fixture()
def rig(tmp_path: Path):
    root = tmp_path
    (root / "fixtures" / "py-fake").mkdir(parents=True)
    write_json(root / "artifacts" / "seams.json", SEAMS)
    hp = root / "artifacts" / "hypotheses.jsonl"
    hp.write_text("".join(json.dumps(h) + "\n" for h in _hyps()),
                  encoding="utf-8")
    return {
        "root": root,
        "hyps": hp,
        "missions": root / "missions",
        "findings": root / "findings",
        "db": root / "ledger.sqlite3",
        "state": root / "run-state.json",
        "seams": root / "artifacts" / "seams.json",
    }


def _run(rig, exec_driver):
    return orchestrator.run_pipeline(
        hyps_path=rig["hyps"], seams_path=rig["seams"],
        missions_dir=rig["missions"], findings_dir=rig["findings"],
        db_path=rig["db"], state_path=rig["state"], repo_root=rig["root"],
        exec_driver=exec_driver, progress=lambda *_: None)


def _finding_files(rig) -> int:
    """Count F-NNNN.json exactly (evidence siblings are F-NNNN.evidence.json)."""
    return len(list(Path(rig["findings"]).glob("F-[0-9][0-9][0-9][0-9].json")))


# ---------------------------------------------------------------------------
# The actual Task-23 contract
# ---------------------------------------------------------------------------

def test_full_run_files_findings_and_completes_state(rig):
    ex = FakeExec()
    summary = _run(rig, ex)
    assert summary["findings"] == 4          # 2 missions x 2 instants, per-instant
    assert summary["invalid_clocks"] == 0
    assert session.load(rig["state"])["completed_missions"] == \
        ["M-T001", "M-T002"]
    # Ledger agrees with the filesystem.
    con_hyps = ledger.load_hypotheses(rig["db"])
    assert {h["status"] for h in con_hyps} == {"confirmed"}
    assert _finding_files(rig) == 4          # one F-file per divergent instant
    # Evidence was persisted under the missions tree.
    runs = list((Path(rig["missions"]) / "M-T001" / "runs").glob("*.json"))
    assert len(runs) >= 1


def test_crash_mid_run_then_resume_does_not_redo_finished_missions(rig):
    crasher = FakeExec(boom_on_mission="M-T002")
    with pytest.raises(RuntimeError, match="simulated crash"):
        _run(rig, crasher)

    # Crash left behind: mission one DONE everywhere, mission two unfinished.
    assert session.load(rig["state"])["completed_missions"] == ["M-T001"]
    con = __import__("sqlite3").connect(rig["db"])
    assert con.execute(
        "SELECT status FROM missions WHERE id='M-T001'").fetchone()[0] == "done"

    healthy = FakeExec()
    summary = _run(rig, healthy)

    # ONLY the interrupted mission was executed after the crash...
    assert [c for c in healthy.calls if c.endswith("-w")] == \
        ["M-T002-w", "M-T002-w"]             # two boundary instants, nothing else
    assert summary["resumed"] is True
    assert summary["skipped_missions"] == 1
    # ...and the end state is identical to an uninterrupted run.
    assert session.load(rig["state"])["completed_missions"] == \
        ["M-T001", "M-T002"]
    assert summary["findings"] == 2          # only mission two's instants here
    assert _finding_files(rig) == 4          # 2 from M-T001 + 2 resumed for M-T002


def test_rerun_of_completed_run_is_a_no_op(rig):
    _run(rig, FakeExec())
    again = FakeExec()
    summary = _run(rig, again)
    assert summary["resumed"] is True
    assert summary["skipped_missions"] == 2
    assert summary["findings"] == 0
    assert not any(c.endswith("-w") for c in again.calls)


def test_invalid_clock_counts_and_marks_mission(rig):
    class LyingExec(FakeExec):
        def __call__(self, *a, **kw):
            out = super().__call__(*a, **kw)
            if kw.get("plan_env") or (len(a) > 4 and a[4]):
                # Strip the proof: silently fell back to wall clock.
                object.__setattr__(out, "stderr", "")
            return out

    summary = _run(rig, LyingExec())
    assert summary["invalid_clocks"] == 2    # both missions' warps refuse
    assert summary["findings"] == 0
    con = __import__("sqlite3").connect(rig["db"])
    assert con.execute(
        "SELECT status FROM missions WHERE id='M-T001'"
    ).fetchone()[0] == "invalid_clock"


def test_orchestrator_rejects_duplicate_mission_ids(rig):
    hp: Path = rig["hyps"]
    hyps = _hyps()
    # 'HYP-Y-T001'[-4:] == 'T001' — collides with HYP-T001's mission id.
    hyps[1]["hyp_id"] = "HYP-Y-T001"
    hp.write_text("".join(json.dumps(h) + "\n" for h in hyps),
                  encoding="utf-8")
    with pytest.raises(ValueError, match="unique"):
        _run(rig, FakeExec())


def test_orchestrator_validates_hypotheses_against_seam_map(rig):
    hp: Path = rig["hyps"]
    bad = _hyps()[0]
    bad["boundary_instants"] = ["2027-03-01T00:00:01"]      # naive + single
    hp.write_text(json.dumps(bad) + "\n", encoding="utf-8")
    with pytest.raises(cart.CartographerError):
        _run(rig, FakeExec())
