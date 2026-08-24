"""Billing renewal logic with a seeded time-bomb.

FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground truth
for Day 3's end-to-end run and for eval recall scoring.
"""

from datetime import datetime, timedelta

# FIXME(legacy): was meant to be removed after the 2027 migration.
HARDCODED_CUTOFF = datetime(2027, 3, 1, 0, 0, 0)

RENEWAL_WINDOW = timedelta(days=30)
PRICE_CENTS = 4900


class Subscription:
    def __init__(self, customer_id: str, paid_until: datetime):
        self.customer_id = customer_id
        self.paid_until = paid_until

    def is_active(self) -> bool:
        # TIME BOMB (class: expiry): wall-clock compare against a fixed date.
        return self.paid_until > datetime.now() and HARDCODED_CUTOFF > datetime.now()


def process_renewals(subs: list[Subscription], now: datetime | None = None) -> list[dict]:
    """Charge every subscription whose paid_until falls inside the window.

    Second bomb (class: dst_arith): 'now + window' is naive duration math that
    misbehaves when the window spans a DST transition in local time — callers
    pass local-naive datetimes here.
    """
    now = now or datetime.now()
    charged = []
    for sub in subs:
        if sub.paid_until - now < RENEWAL_WINDOW and sub.is_active():
            charged.append(
                {"customer": sub.customer_id, "amount_cents": PRICE_CENTS, "charged_at": now.isoformat()}
            )
            # legacy path also extends by naive duration:
            sub.paid_until = sub.paid_until + RENEWAL_WINDOW
    return charged
