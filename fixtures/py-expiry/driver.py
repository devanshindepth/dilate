"""Fixture driver: observable state dump used by Warper runs.

Prints a JSON snapshot of billing behavior under the CURRENT clock. The Warper
runs this at T0 (baseline) and at boundary instants; divergences between
snapshots are findings.
"""

import json
import sys
from datetime import datetime

sys.path.insert(0, "src")

from billing.renewal import Subscription, process_renewals  # noqa: E402


def main() -> None:
    subs = [
        Subscription("cust-001", datetime(2030, 1, 1)),   # long-lived, active
        Subscription("cust-002", datetime(2026, 9, 1)),   # inside renewal window near warp targets
    ]
    charges = process_renewals(subs)
    snapshot = {
        "clock_now": datetime.now().isoformat(),
        "active_flags": {s.customer_id: s.is_active() for s in subs},
        "paid_until": {s.customer_id: s.paid_until.isoformat() for s in subs},
        "charges": charges,
        "total_charged_cents": sum(c["amount_cents"] for c in charges),
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
