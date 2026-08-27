"""Fixture driver: observable state dump used by Warper runs.

Prints a JSON snapshot of scheduling behavior under the CURRENT clock. The
Warper runs this at T0 (baseline) and at boundary instants; divergences
between snapshots are findings.

The anchor is derived from THIS RUN's own warped wall clock: a 09:00
America/New_York meeting stored as a UTC instant. Crossing the spring-forward
fold (2026-03-08 02:00 local) between anchor and anchor+24h makes the 'daily'
meeting land at 10:00 local — on_time flips True->False and probe.is_dst
flips False->True. That is the executed dst_arith divergence.
"""

import json
import sys
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

sys.path.insert(0, "src")

from scheduling.meetings import describe_instant, next_daily_meeting  # noqa: E402

NY = ZoneInfo("America/New_York")


def main() -> None:
    now = datetime.now(timezone.utc)   # aware; the shim moves this clock

    # The stored anchor: today at 09:00 New York, kept as a UTC instant —
    # exactly how a calendar service would persist "the next meeting".
    wall = now.astimezone(NY)
    anchor_local = wall.replace(hour=9, minute=0, second=0, microsecond=0)
    anchor_utc = anchor_local.astimezone(timezone.utc)

    nxt = next_daily_meeting(anchor_utc)

    snapshot = {
        "clock_now": now.isoformat(),
        "anchor_local": anchor_local.isoformat(),
        "next_utc": nxt["utc"],
        "next_local_iso": nxt["local_iso"],
        "next_local_hour": nxt["local_hour"],
        "next_on_time": nxt["on_time"],
        "probe": describe_instant(now),
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
