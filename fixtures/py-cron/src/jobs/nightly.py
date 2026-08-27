"""Nightly batch scheduler with a seeded drift bug.

FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground truth
for Day 4's sched_drift warp scenario and for eval recall scoring.
"""

from datetime import datetime

CRON = "0 2 * * *"          # "run at 02:00" — intended: America/New_York wall time
CRON_TZ = "UTC"             # legacy deployment assumption (the bug)
BATCH_ID = "nightly-rollup"


def should_fire(now: datetime) -> bool:
    """Fire when the clock hits the top of the 02:00 hour.

    TIME BOMB (class: sched_drift): the cron string is evaluated against the
    container's UTC wall clock, so the batch fires at 02:00 UTC = 21:00/22:00
    in New York — never at the promised local night. Across a DST fold the
    UTC-vs-local gap itself changes by an hour.
    """
    return now.hour == 2 and now.minute == 0


def fire_batch(now: datetime) -> dict:
    """Execute the nightly batch; returns its observable outcome."""
    return {
        "batch_id": BATCH_ID,
        "fired_at_utc": now.isoformat(),
        "fired_local_hour": None,   # filled by the driver (zoneinfo on host side)
        "rows_written": 137,
        "window_label": f"{now:%Y%m%d}",
    }


class NightlyScheduler:
    """Evaluates CRON against whatever wall clock the process is handed."""

    def __init__(self, cron: str = CRON, tz_name: str = CRON_TZ):
        self.cron = cron
        self.tz_name = tz_name
        self.fires: list[dict] = []

    def tick(self, now: datetime) -> dict | None:
        if should_fire(now):
            out = fire_batch(now)
            self.fires.append(out)
            return out
        return None

    @property
    def fire_count(self) -> int:
        return len(self.fires)
