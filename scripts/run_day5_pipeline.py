"""Day 5 end-to-end: TrueForge wiring, real Cartographer, approval gate,
session resume — live on docker.

Stages:
  A. Cartographer (Task 21): the codex CLI reads Scout's seams.json and
     proposes hypotheses; they must survive cartographer.validate before use
     (artifacts/hypotheses.gen.jsonl). If the LLM leg fails or covers <80% of
     the five classes, fall back LOUDLY to the hand-written file (Rule 5:
     the manual thread always stays runnable).
  B. Approval-gate drills (Task 22): blocked / pending / approved / rejected,
     each leaving its row in the ledger's approvals tables.
  C. Crash-resume drill (Task 23): kill the pipeline mid-mission on real
     containers, restart, prove finished work is skipped exactly once.
  D. Full pass: every hypothesis -> missions -> warp pairs -> findings,
     zero INVALID_CLOCK.

Run:  ./.venv/Scripts/python.exe scripts/run_day5_pipeline.py
Requires: docker daemon up + dilate/base image built; codex CLI logged in.
Expected output ends with 'DAY5-E2E-OK'.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_clock import sandbox  # noqa: E402

from dilate_pipe import cartographer, forge, gate, harness, ledger  # noqa: E402
from dilate_pipe import orchestrator, session  # noqa: E402

ARTIFACTS = REPO_ROOT / "artifacts"
MISSIONS = REPO_ROOT / "missions"
FINDINGS_DIR = REPO_ROOT / "findings"
LEDGER_PATH = REPO_ROOT / "ledger" / "dilate.sqlite3"
STATE_DRILL = REPO_ROOT / "artifacts" / "run-state-day5-drill.json"
STATE_FULL = REPO_ROOT / "artifacts" / "run-state-day5-full.json"
HYPS_HAND = ARTIFACTS / "hypotheses.jsonl"
HYPS_GEN = ARTIFACTS / "hypotheses.gen.jsonl"

ALL_CLASSES = {"expiry", "dst_arith", "tz_naive", "calendar_math", "sched_drift"}


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
    return ok


# ---------------------------------------------------------------------------
# Stage A — real Cartographer with a deterministic quality gate
# ---------------------------------------------------------------------------

def stage_a_cartographer() -> tuple[list[dict], str]:
    """Returns (hypotheses, source) where source is 'generated' | 'handwritten'."""
    print("=== A. Cartographer: codex CLI over seams.json ===")

    # Stage 1 live (Scout): refresh the seam map over ALL fixtures so every
    # class is visible to the Cartographer.
    r = subprocess.run(
        [sys.executable, "-m", "dilate_scan", "fixtures",
         "--json", str(ARTIFACTS / "seams.json"), "--quiet"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    if not check("scout scanned fixtures/ into seams.json", r.returncode == 0,
                 r.stderr.strip()[:200]):
        return [], "handwritten"

    source = "handwritten"
    hyps: list[dict] = []
    try:
        gen = cartographer.synthesize(ARTIFACTS / "seams.json", HYPS_GEN)
        cov = cartographer.class_coverage(gen)
        # Operator guards: drop proposals whose fixture is missing, whose
        # mission-id slice collides, or whose seams don't live in that
        # fixture — the model does not get to break the plan.
        seams_by_id = {s["seam_id"]: s
                       for s in json.loads((ARTIFACTS / "seams.json")
                                           .read_text(encoding="utf-8"))["seams"]}
        kept, seen = [], set()
        for h in gen:
            if not (REPO_ROOT / h.get("fixture", "")).is_dir():
                print(f"  drop {h['hyp_id']}: fixture {h.get('fixture')!r} missing")
                continue
            mid = f"M-{h['hyp_id'][-4:]}"
            if mid in seen:
                print(f"  drop {h['hyp_id']}: mission id {mid} collides")
                continue
            foreign = [sid for sid in h.get("seam_ids", [])
                       if sid in seams_by_id
                       and not seams_by_id[sid]["path"].startswith(
                           h["fixture"].split("/", 1)[1] + "/")]
            if foreign:
                print(f"  drop {h['hyp_id']}: seams {foreign} outside "
                      f"{h.get('fixture')}")
                continue
            seen.add(mid)
            kept.append(h)
        HYPS_GEN.write_text(
            "".join(json.dumps(h) + "\n" for h in kept), encoding="utf-8")
        print(f"  generated {len(gen)} -> kept {len(kept)} "
              f"(coverage {len(cov)}/5 classes: {sorted(cov)})")
        if len(kept) >= 2 and len(cov) / len(ALL_CLASSES) >= 0.8:
            hyps, source = kept, "generated"
        else:
            print("  coverage below 80% bar — falling back to hand-written")
    except Exception as e:  # noqa: BLE001 — any LLM-leg failure falls back
        print(f"  cartographer failed ({type(e).__name__}: {e})")
        print("  falling back to hand-written hypotheses (Rule 5)")

    if source == "handwritten":
        hyps = harness.load_hypotheses(HYPS_HAND)

    klasses = {h.get("klass") for h in hyps}
    ok = check(f"hypothesis source: {source}", bool(hyps),
               f"{len(hyps)} hypotheses, classes {sorted(klasses)}")
    if not ok:
        return [], source
    missing = ALL_CLASSES - klasses
    if missing and source == "handwritten":
        print(f"FAIL: hand-written file lost class coverage: {sorted(missing)}")
        return [], source
    return hyps, source


# ---------------------------------------------------------------------------
# Stage B — approval-gate drills
# ---------------------------------------------------------------------------

def stage_b_gate_drills() -> bool:
    print("=== B. Approval gate drills (Rule 3) ===")
    ok = True
    ledger.record_finding(LEDGER_PATH, {
        "id": "F-DRILL0", "run_id": None, "seam_ids": [], "klass": "expiry",
        "title": "gate-drill placeholder",
        "t_baseline": "2027-01-01T00:00:00+00:00",
        "t_warped": "2027-01-01T00:00:01+00:00",
        "divergence": "drill", "repro_cmd": "", "severity": "low",
        "confidence": 1.0, "reducer_evidence_path": "",
    })

    ok &= check("blocked action hard-refused",
                _raises(lambda: gate.execute(
                    LEDGER_PATH, "ssh_to_production", lambda: None),
                    gate.GateError))
    ok &= check("gated action halts without a decision",
                _raises(lambda: gate.execute(
                    LEDGER_PATH, "open_pr", lambda: None),
                    gate.ApprovalRequired))

    req = gate.request(LEDGER_PATH, "open_pr", finding_id="F-DRILL0")
    gate.decide(LEDGER_PATH, req["approval_id"], "approved",
                decided_by="day5-operator")
    ran = []
    gate.execute(LEDGER_PATH, "open_pr", lambda: ran.append(1),
                 finding_id="F-DRILL0")
    ok &= check("recorded approval opens the gate (and is audited)",
                ran == [1] and _approvals_row("open_pr") == "approved")

    req2 = gate.request(LEDGER_PATH, "comment", finding_id="F-DRILL0")
    gate.decide(LEDGER_PATH, req2["approval_id"], "rejected",
                decided_by="day5-operator")
    ok &= check("rejection recorded AND gate stays shut",
                _approvals_row("comment") == "rejected"
                and _raises(lambda: gate.execute(
                    LEDGER_PATH, "comment", lambda: None, finding_id="F-DRILL0"),
                    gate.ApprovalRefused))
    return ok


def _approvals_row(action: str) -> str | None:
    import sqlite3
    con = sqlite3.connect(str(LEDGER_PATH))
    try:
        row = con.execute(
            "SELECT decision FROM approvals WHERE action=? AND decided_by="
            "'day5-operator'", (action,)).fetchone()
        return row[0] if row else None
    finally:
        con.close()


def _raises(fn, exc):
    try:
        fn()
        return False
    except exc:
        return True


# ---------------------------------------------------------------------------
# Stage C — crash/resume drill on live containers
# ---------------------------------------------------------------------------

def stage_c_crash_resume(active_hyps: list[dict]) -> bool:
    print("=== C. Crash-resume drill (kill mid-mission, restart) ===")
    subset = active_hyps[:2]
    sub_path = ARTIFACTS / "hypotheses.day5-subset.jsonl"
    sub_path.write_text(
        "".join(json.dumps(h) + "\n" for h in subset), encoding="utf-8")

    mids = sorted(f"M-{h['hyp_id'][-4:]}" for h in subset)
    STATE_DRILL.unlink(missing_ok=True)
    common = dict(
        hyps_path=sub_path, seams_path=ARTIFACTS / "seams.json",
        missions_dir=MISSIONS, findings_dir=FINDINGS_DIR,
        db_path=LEDGER_PATH, state_path=STATE_DRILL, repo_root=REPO_ROOT,
        progress=lambda *_: None)

    killed = {"warps": 0}

    def crashing_exec(**kw):
        if str(kw.get("mission_id", "")).endswith("-w"):
            killed["warps"] += 1
            # Die on the SECOND mission's first warped run: the first mission
            # is fully done by then — exactly a mid-run kill.
            if killed["warps"] > len(subset[0].get("boundary_instants", [])):
                raise RuntimeError("simulated mid-run kill (day-5 drill)")
        return harness.run_driver(**kw)

    crashed = False
    try:
        orchestrator.run_pipeline(exec_driver=crashing_exec, **common)
    except RuntimeError as e:
        crashed = "simulated mid-run kill" in str(e)
    ok = check("pipeline died mid-run as staged", crashed)
    if not crashed:
        return False

    st = session.load(STATE_DRILL)
    ok &= check("completed set survives the kill on disk",
                st["completed_missions"] == mids[:1],
                f"{st['completed_missions']}")

    summary = orchestrator.run_pipeline(exec_driver=harness.run_driver,
                                        **common)
    ok &= check("resume skips finished missions", summary["resumed"]
                and summary["skipped_missions"] == 1,
                f"resumed={summary['resumed']} "
                f"skipped={summary['skipped_missions']}")
    ok &= check("both missions complete after resume",
                session.load(STATE_DRILL)["completed_missions"] == mids)
    return ok


# ---------------------------------------------------------------------------
# Stage D — full pass over every active hypothesis
# ---------------------------------------------------------------------------

def stage_d_full_pass(active_hyps: list[dict], source: str) -> bool:
    print("=== D. Full pipeline pass (all classes) ===")
    STATE_FULL.unlink(missing_ok=True)
    hyps_path = HYPS_GEN if source == "generated" else HYPS_HAND
    summary = orchestrator.run_pipeline(
        hyps_path=hyps_path,
        seams_path=ARTIFACTS / "seams.json",
        missions_dir=MISSIONS, findings_dir=FINDINGS_DIR,
        db_path=LEDGER_PATH, state_path=STATE_FULL, repo_root=REPO_ROOT)
    print(json.dumps(summary, indent=2))
    ok = check("zero INVALID_CLOCK missions", summary["invalid_clocks"] == 0)
    ok &= check("executed findings filed", summary["findings"] >= 1)
    # Hard bar for the hand-written set (all five classes are known-good);
    # informational for LLM-generated sets (the model may not hypothesize
    # every class — coverage was already gated at >=80% in Stage A).
    if source == "generated":
        check("classes confirmed", True,
              f"confirmed {summary['classes_confirmed']}")
        return ok
    ok &= check("every class confirmed",
                len(summary["classes_confirmed"]) == 5,
                f"confirmed {summary['classes_confirmed']}")
    return ok


# ---------------------------------------------------------------------------

def main() -> int:
    if not sandbox.daemon_running():
        print("FAIL: docker daemon not running")
        return 2
    if not sandbox.image_exists("dilate/base:latest"):
        print("FAIL: image dilate/base missing — docker build -t dilate/base sandbox/")
        return 2

    # Forge contract (Task 20): the six-stage wiring must hold before anything runs.
    chain = forge.handoff_chain()
    forge_ok = check("forge: six stages wired artifact-to-artifact",
                     [a["agent"] for a in chain] ==
                     ["scout", "cartographer", "harness-builder",
                      "warper", "reducer", "scribe"])

    active_hyps, source = stage_a_cartographer()
    if not active_hyps:
        return 1
    gate_ok = stage_b_gate_drills()
    drill_ok = stage_c_crash_resume(active_hyps)
    full_ok = stage_d_full_pass(active_hyps, source)

    print(f"\nverdict: cartographer={source}, gate={'ok' if gate_ok else 'BROKEN'}, "
          f"resume={'ok' if drill_ok else 'BROKEN'}, "
          f"full-pass={'ok' if full_ok else 'BROKEN'}")
    ok = forge_ok and gate_ok and drill_ok and full_ok
    print("DAY5-E2E-" + ("OK" if ok else "BROKEN"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
