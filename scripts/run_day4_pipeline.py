"""Day 4 end-to-end thread: warp scenarios for ALL FIVE bug classes, live.

Extends the day-3 spine (hypotheses -> missions -> runs -> findings -> ledger)
to every class: expiry, dst_arith, tz_naive, calendar_math, sched_drift —
each against its own named fixture with hand-written hypotheses (Rule 5 still
holds; Cartographer arrives on day 5).

Run:  ./.venv/Scripts/python.exe scripts/run_day4_pipeline.py
Requires: docker daemon up + dilate/base image built.
Expected output ends with 'DAY4-E2E-OK'.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_clock import sandbox  # noqa: E402

from dilate_pipe import harness, ledger, reducer, warper  # noqa: E402

ARTIFACTS = REPO_ROOT / "artifacts"
MISSIONS = REPO_ROOT / "missions"
FINDINGS_DIR = REPO_ROOT / "findings"
LEDGER_PATH = REPO_ROOT / "ledger" / "dilate.sqlite3"

ALL_CLASSES = {"expiry", "dst_arith", "tz_naive", "calendar_math", "sched_drift"}


def _loud_exec(**kwargs):
    """harness.run_driver with a progress line."""
    result = harness.run_driver(**kwargs)
    print(f"    ran {' '.join(kwargs['cmd'])!r} under "
          f"{kwargs.get('plan_env', {}).get('DILATE_EPOCH', 'REAL TIME')} "
          f"-> exit={result.exit_code} clock={result.snapshot.get('clock_now')}")
    return result


def main() -> int:
    if not sandbox.daemon_running():
        print("FAIL: docker daemon not running")
        return 2
    if not sandbox.image_exists("dilate/base:latest"):
        print("FAIL: image dilate/base missing — docker build -t dilate/base sandbox/")
        return 2

    ARTIFACTS.mkdir(exist_ok=True)
    run_id = ledger.record_run_started(
        LEDGER_PATH, repo_url="fixtures/all-classes", repo_sha=_git_sha())
    print(f"=== {run_id}: all five classes ===")

    # Stage 1 (hand-written hypotheses — Cartographer bypassed per Rule 5).
    hyps = harness.load_hypotheses(ARTIFACTS / "hypotheses.jsonl")
    klasses_in_file = {h.get("klass") for h in hyps}
    missing = ALL_CLASSES - klasses_in_file
    if missing:
        print(f"FAIL: hypotheses.jsonl lacks scenarios for {sorted(missing)}")
        return 2
    ledger.record_hypotheses(LEDGER_PATH, hyps)
    print(f"hypotheses loaded: {[h['hyp_id'] for h in hyps]}")

    # Stage 2 (Harness Builder v0): one manifest per hypothesis.
    manifests = {}
    for h in hyps:
        m = harness.build_manifest(MISSIONS, h, mission_id=f"M-{h['hyp_id'][-4:]}")
        manifests[m["mission_id"]] = m
        ledger.record_mission(
            LEDGER_PATH, mission_id=m["mission_id"], hypothesis_id=m["hypothesis_id"],
            manifest_path=f"missions/{m['mission_id']}/manifest.json")
        ledger.set_hypothesis_status(LEDGER_PATH, m["hypothesis_id"], "missioned")

    # Stage 3 (Warper): ONE real-clock baseline PER FIXTURE (drivers differ),
    # then a frozen warp per boundary instant.
    baselines: dict[str, warper.RunPair] = {}

    def baseline_provider(m):
        fixture = m["repo_hostpath"]
        if fixture not in baselines:
            def _run():
                r = harness.run_driver(
                    image=m["image"], repo_hostpath=m["repo_hostpath"],
                    cmd=m["driver_cmd"], mission_id=f"{m['mission_id']}-b",
                    plan_env=None)
                print(f"    baseline [{Path(fixture).name}] under REAL TIME "
                      f"-> exit={r.exit_code} clock={r.snapshot.get('clock_now')}")
                return r.snapshot
            baselines[fixture] = warper.cached_baseline(_run)
        return baselines[fixture]

    findings_written, invalid_clocks, refuted = [], 0, []
    for m in sorted(manifests.values(), key=lambda x: x["mission_id"]):
        for instant in m["boundary_instants"]:
            print(f"-- {m['mission_id']} ({m['klass']}) warp -> {instant}")
            try:
                pair = warper.run_pair(
                    manifest=m, boundary_instant=instant,
                    baseline_snapshot_fn=baseline_provider(m),
                    exec_driver=_loud_exec, missions_dir=MISSIONS)
            except warper.InvalidClockError as e:
                invalid_clocks += 1
                ledger.set_mission_status(LEDGER_PATH, m["mission_id"], "invalid_clock")
                print(f"    INVALID_CLOCK: {e}")
                continue

            if pair.diverged:
                fpath = reducer.package_finding(pair, m, FINDINGS_DIR, run_id=run_id)
                finding = json.loads(fpath.read_text(encoding="utf-8"))
                ledger.record_finding(LEDGER_PATH, finding)
                ledger.set_hypothesis_status(LEDGER_PATH, m["hypothesis_id"], "confirmed")
                findings_written.append(finding)
                print(f"    DIVERGED: {finding['divergence'][:160]}")
                print(f"    filed {finding['id']} severity={finding['severity']} "
                      f"confidence={finding['confidence']}")
            else:
                ledger.set_hypothesis_status(LEDGER_PATH, m["hypothesis_id"], "refuted")
                refuted.append((m["hypothesis_id"], instant))
                print("    no divergence at this instant")
            ledger.set_mission_status(LEDGER_PATH, m["mission_id"], "done")

    confirmed_klasses = {f["klass"] for f in findings_written}
    summary = (f"{len(findings_written)} finding(s) across "
               f"{len(confirmed_klasses)}/5 classes, {len(refuted)} refuted, "
               f"{invalid_clocks} invalid-clock")
    ledger.finish_run(LEDGER_PATH, run_id, verdict_summary=summary)
    print(f"\nverdict: {summary}")
    for f in findings_written:
        print(f"  {f['id']} [{f['klass']}] {f['title'][:90]}")
    if refuted:
        print(f"  refuted: {[f'{h}@{i}' for h, i in refuted]}")

    ok = (confirmed_klasses == ALL_CLASSES) and invalid_clocks == 0
    print("DAY4-E2E-" + ("OK" if ok else "BROKEN"))
    return 0 if ok else 1


def _git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                              capture_output=True, text=True, timeout=10).stdout.strip()
    except Exception:
        return ""


if __name__ == "__main__":
    sys.exit(main())
