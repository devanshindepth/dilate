"""Fixture driver: observable state dump used by Warper runs.

Prints a JSON snapshot of scheduler behavior under the CURRENT clock. The
Warper runs this at T0 (baseline) and at boundary instants; divergences
between snapshots are findings.
"""

import json
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, "src")

from jobs.nightly import CRON, NightlyScheduler  # noqa: E402

NY = ZoneInfo("America/New_York")


def main() -> None:
    now = datetime.now(timezone.utc)
    sched = NightlyScheduler()
    fired = sched.tick(now)
    local = now.astimezone(NY)
    snapshot = {
        "clock_now": now.isoformat(),
        "cron": CRON,
        "fired_this_tick": fired is not None,
        "rows_written": fired["rows_written"] if fired else 0,
        "utc_hour": now.hour,
        "ny_local_iso": local.isoformat(),
        "ny_local_hour": local.hour,
        # How far the 02:00-UTC cron fire lands from the promised 02:00 local:
        # 19h in EST, 20h in EDT — the fold moves it by one hour.
        "drift_hours": (local.hour - 2) % 24,
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
