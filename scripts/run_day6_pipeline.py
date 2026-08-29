"""Day 6 end-to-end: JavaScript support, live on docker.

Task 24 proof: the pipeline runs Node fixtures end-to-end —
hypotheses -> missions -> warp pairs -> findings -> ledger — with the JS
shim preloaded via NODE_OPTIONS and every warped run passing the Rule-2
clock-proof gate (shim ACTIVE banner + moved clock).

Run:  ./.venv/Scripts/python.exe scripts/run_day6_pipeline.py
Requires: docker daemon up + dilate/base image built.
Expected output ends with 'DAY6-E2E-OK'.
"""

import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_clock import sandbox  # noqa: E402

from dilate_pipe import harness, ledger, orchestrator  # noqa: E402

ARTIFACTS = REPO_ROOT / "artifacts"
MISSIONS = REPO_ROOT / "missions"
FINDINGS_DIR = REPO_ROOT / "findings"
LEDGER_PATH = REPO_ROOT / "ledger" / "dilate.sqlite3"
STATE = REPO_ROOT / "artifacts" / "run-state-day6.json"

JS_CLASSES = {"expiry", "tz_naive"}


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}" +
          (f" — {detail}" if detail else ""))
    return ok


def _loud_exec(**kwargs):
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

    # Stage 1 (Scout): refresh the unified seam map over ALL fixtures.
    r = subprocess.run(
        [sys.executable, "-m", "dilate_scan", "fixtures",
         "--json", str(ARTIFACTS / "seams.json"), "--quiet"],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120)
    if not check("scout scanned fixtures/ into seams.json", r.returncode == 0,
                 r.stderr.strip()[:200]):
        return 1

    # Stage 2: hand-written hypotheses (Rule 5), filtered to JS fixtures.
    hyps = [h for h in harness.load_hypotheses(ARTIFACTS / "hypotheses.jsonl")
            if h.get("fixture", "").startswith("fixtures/js-")]
    js_path = ARTIFACTS / "hypotheses.day6-js.jsonl"
    js_path.write_text(
        "".join(json.dumps(h) + "\n" for h in hyps), encoding="utf-8")
    klasses = {h["klass"] for h in hyps}
    if not check("day-6 JS hypotheses selected", bool(hyps),
                 f"{len(hyps)} hypotheses, classes {sorted(klasses)}"):
        return 1
    if not check("both day-6 classes present", JS_CLASSES <= klasses,
                 f"{sorted(klasses)}"):
        return 1

    # Stage 3: full orchestrated pass over the JS subset.
    STATE.unlink(missing_ok=True)
    summary = orchestrator.run_pipeline(
        hyps_path=js_path,
        seams_path=ARTIFACTS / "seams.json",
        missions_dir=MISSIONS, findings_dir=FINDINGS_DIR,
        db_path=LEDGER_PATH, state_path=STATE, repo_root=REPO_ROOT,
        progress=lambda *_: None)
    print(json.dumps(summary, indent=2))

    ok = check("zero INVALID_CLOCK missions", summary["invalid_clocks"] == 0)
    ok &= check("JS findings executed", summary["findings"] >= 1,
                f"{summary['findings']} finding(s)")
    ok &= check("every day-6 class confirmed",
                set(summary["classes_confirmed"]) == JS_CLASSES,
                f"{summary['classes_confirmed']}")

    print("DAY6-E2E-" + ("OK" if ok else "BROKEN"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
