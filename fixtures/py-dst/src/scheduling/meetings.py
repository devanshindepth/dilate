"""Meeting scheduler with a seeded DST bug.

FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground truth
for Day 4's dst_arith warp scenario and for eval recall scoring.
"""

from datetime import datetime, timedelta, timezone

MEETING_HOUR = 9  # 09:00 local, the hour the business promises its customers
DURATION = timedelta(minutes=30)


def next_daily_meeting(stored_instant: datetime) -> dict:
    """Schedule the next daily meeting exactly 24h after the stored instant.

    TIME BOMB (class: dst_arith): the calendar's storage layer hands us UTC
    instants, and this code advances them with a FIXED duration. Absolute-time
    arithmetic ignores the wall clock, so once a DST fold sits between the
    anchor and anchor+24h the 'daily 09:00' meeting renders an hour late in
    New York (10:00 after spring-forward).
    """
    nxt = stored_instant.astimezone(timezone.utc) + timedelta(days=1)
    local = nxt.astimezone(_zone())
    return {
        "utc": nxt.isoformat(),
        "local_iso": local.isoformat(),
        "local_hour": local.hour,
        "on_time": local.hour == MEETING_HOUR,
        "duration_minutes": int(DURATION.total_seconds() // 60),
    }


def _zone():
    from zoneinfo import ZoneInfo
    return ZoneInfo("America/New_York")


def describe_instant(dt: datetime) -> dict:
    """Observable wall-clock facts about a tz-aware instant (driver probe)."""
    local = dt.astimezone(_zone())
    return {
        "offset_hours": local.utcoffset().total_seconds() / 3600,
        "local_hour": local.hour,
        "is_dst": bool(local.dst()),
        "local_date": local.date().isoformat(),
    }
