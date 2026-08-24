"""Day-1 live proof: time-travel differential against the seeded py-expiry fixture.

Runs the SAME command twice in the dilate/base sandbox:
  1. unwarped (real clock)
  2. frozen at 2026-12-15T12:00:00Z (inside the renewal window, before cutoff)

If libfaketime + shims work, the two snapshots must diverge — the seed money
for every finding Dilate will ever file.

Run: ./.venv/Scripts/python.exe scripts/live_warp_check.py
"""

import json
import sys

from dilate_clock import faketime, sandbox

IMAGE = "dilate/base:latest"
FIXTURE_HOST = "D:/coding/dilate/fixtures/py-expiry"
CMD = ["python", "driver.py"]


def run(plan_env=None, label=""):
    r = sandbox.run_mission(
        image=IMAGE,
        cmd=CMD,
        plan_env=plan_env or {},
        extra_env={"DILATE_MISSION_ID": f"M-day1smoke-{label}"},
        mounts=[(FIXTURE_HOST, "/workspace")],
        timeout_s=120,
    )
    print(f"--- {label}: exit={r.exit_code}")
    if r.stderr.strip():
        print("stderr:", r.stderr.strip()[:500])
    return r


def main() -> int:
    if not sandbox.daemon_running():
        print("FAIL: docker daemon not running")
        return 2
    if not sandbox.image_exists(IMAGE):
        print(f"FAIL: image {IMAGE} missing — docker build -t {IMAGE} sandbox/")
        return 2

    base = run(label="baseline")
    if base.exit_code != 0:
        print("FAIL: baseline run failed");  print(base.stdout[-800:]); return 1

    plan = faketime.freeze("2026-12-15T12:00:00Z")
    warped = run(plan_env=plan.env, label="warped@2026-12-15")
    if warped.exit_code != 0:
        print("FAIL: warped run failed");   print(warped.stdout[-800:]); return 1

    s_base = json.loads(base.stdout[base.stdout.index("{"):])
    s_warp = json.loads(warped.stdout[warped.stdout.index("{"):])

    print("\n=== DIFFERENTIAL ===")
    print("baseline clock :", s_base["clock_now"])
    print("warped   clock :", s_warp["clock_now"])
    print("charges baseline:", len(s_base["charges"]), "| warped:", len(s_warp["charges"]))
    print("total cents     :", s_base["total_charged_cents"], "→", s_warp["total_charged_cents"])
    print("paid_until drift:", s_base["paid_until"], "→", s_warp["paid_until"])

    checks = {
        "clock actually warped": s_warp["clock_now"].startswith("2026-12-15"),
        "shim reported ACTIVE" : "[dilate-shim] ACTIVE" in warped.stderr,
        "behavior diverged"    : (
            s_base["total_charged_cents"] != s_warp["total_charged_cents"]
            or s_base["paid_until"] != s_warp["paid_until"]
            or [c["charged_at"] for c in s_base["charges"]] != [c["charged_at"] for c in s_warp["charges"]]
        ),
    }
    ok = True
    for name, passed in checks.items():
        print(("PASS " if passed else "FAIL ") + name)
        ok = ok and passed
    print("\nLIVE-WARP-" + ("OK" if ok else "BROKEN"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
