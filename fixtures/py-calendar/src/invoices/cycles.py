"""Invoice cycles with a seeded calendar-math bug.

FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground truth
for Day 4's calendar_math warp scenario and for eval recall scoring.
"""

import calendar
from datetime import date

PRICE_CENTS = 4900


def next_invoice_date(paid_through: date) -> date:
    """Same-day-next-month invoice date, computed the naive way.

    TIME BOMB (class: calendar_math): '.replace(month=+1)' lands on Feb 31
    for a Jan-31 paid_through and raises; the catch clamps to the last real
    day of February. The customer's invoice day silently slides from the 31st
    to the 28th — no exception escapes, the cycle just shifts.
    """
    try:
        return paid_through.replace(month=paid_through.month + 1)
    except ValueError:
        month, year = paid_through.month + 1, paid_through.year
        if month > 12:
            month, year = 1, year + 1
        last = calendar.monthrange(year, month)[1]
        return paid_through.replace(year=year, month=month,
                                    day=min(paid_through.day, last))


def cycle_snapshot(today: date) -> dict:
    """Observable billing state for the cycle starting at `today`."""
    nxt = next_invoice_date(today)
    return {
        "clock_today": today.isoformat(),
        "next_invoice_date": nxt.isoformat(),
        "next_invoice_month": nxt.month,
        # The bomb's signature: the promised same-day-next-month contract
        # silently breaks whenever `today` sits on a day too big for the
        # next month (Jan 31 -> Feb 28).
        "cycle_day_preserved": nxt.day == today.day,
        "clamp_applied": nxt.day != today.day,
        "amount_due_cents": PRICE_CENTS,
    }
