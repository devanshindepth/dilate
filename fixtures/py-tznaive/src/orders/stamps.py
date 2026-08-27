"""Order stamping with a seeded tz-naive bug.

FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground truth
for Day 4's tz_naive warp scenario and for eval recall scoring.
"""

from datetime import datetime


def stamp_order(order_id: str) -> dict:
    """Stamp an order with a NAIVE wall-clock timestamp.

    TIME BOMB (class: tz_naive): naive datetime.now() is rendered as if it
    were UTC, so the stored instant shifts by the local UTC offset. The same
    physical moment is stamped up to 24h apart depending on which container
    timezone the code happens to run in.
    """
    naive = datetime.now()                       # naive wall clock
    return {
        "order_id": order_id,
        "stamped_at": naive.isoformat(),         # no offset — ambiguous by construction
        "stamped_utc": naive.isoformat() + "Z",  # mislabel: naive read as UTC
    }


def day_rolled_over(now: datetime | None = None) -> bool:
    """True when the (naive) clock says the business day has turned."""
    now = now or datetime.now()
    return now.hour < 6  # "night" batch cutoff at 06:00 local
