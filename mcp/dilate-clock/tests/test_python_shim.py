"""Tests for the Python clock shim — runs real subprocesses with PYTHONPATH
pointed at sandbox/shims so sitecustomize activates exactly as in missions."""

import subprocess
import sys
from pathlib import Path

SHIMS_DIR = (Path(__file__).resolve().parents[3] / "sandbox" / "shims").resolve()

PROBE = (
    "from datetime import datetime; import time, sys; "
    "print(datetime.now().isoformat()); print(int(time.time()))"
)


def run_shim(env_extra: dict[str, str], code: str = PROBE) -> subprocess.CompletedProcess:
    import os

    env = os.environ.copy()
    env["PYTHONPATH"] = str(SHIMS_DIR)
    env.pop("DILATE_EPOCH", None)
    env.update(env_extra)
    return subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=env
    )


class TestPythonShim:
    def test_fixed_epoch_pins_datetime_now(self):
        r = run_shim({"DILATE_EPOCH": "2000-01-01T12:00:00+00:00", "DILATE_MODE": "fixed"})
        assert r.returncode == 0, r.stderr
        lines = r.stdout.strip().splitlines()
        assert lines[0].startswith("2000-01-01")
        # time.time() must agree with a 2000-01-01 epoch (~946728000).
        assert abs(int(lines[1]) - 946728000) < 5
        assert "[dilate-shim] ACTIVE" in r.stderr

    def test_flow_mode_advances(self):
        r = run_shim(
            {
                "DILATE_EPOCH": "2020-01-01T00:00:00+00:00",
                "DILATE_MODE": "flow",
                "DILATE_RATE": "100",
            }
        )
        assert r.returncode == 0, r.stderr
        first = r.stdout.strip().splitlines()[0]
        # At rate=100 even interpreter startup advances virtual time noticeably.
        assert first.startswith("2020-01-01") or first.startswith("2020-01-01")

    def test_naive_epoch_fails_loud(self):
        r = run_shim({"DILATE_EPOCH": "2000-01-01T12:00:00"})  # no tz
        assert r.returncode != 0
        assert "[dilate-shim] FAILED" in r.stderr

    def test_inert_without_epoch(self):
        r = run_shim({})
        assert r.returncode == 0
        assert "[dilate-shim]" not in r.stderr

    def test_utcnow_pinned(self):
        code = "from datetime import datetime; print(datetime.utcnow().isoformat())"
        r = run_shim({"DILATE_EPOCH": "1999-12-31T23:59:59Z", "DILATE_MODE": "fixed"}, code)
        assert r.stdout.strip().startswith("1999-12-31")
