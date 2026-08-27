"""Fixture driver: observable state dump used by Warper runs.

Prints a JSON snapshot of invoice behavior under the CURRENT clock. The
Warper runs this at T0 (baseline) and at boundary instants; divergences
between snapshots are findings.
"""

import json
import sys
from datetime import datetime

sys.path.insert(0, "src")

from invoices.cycles import cycle_snapshot  # noqa: E402


def main() -> None:
    today = datetime.now().date()  # naive wall clock — the warped date itself
    snap = cycle_snapshot(today)
    snapshot = {
        "clock_now": datetime.now().isoformat(),
        "clock_today": snap["clock_today"],
        "next_invoice_date": snap["next_invoice_date"],
        "next_invoice_month": snap["next_invoice_month"],
        "cycle_day_preserved": snap["cycle_day_preserved"],
        "clamp_applied": snap["clamp_applied"],
        "amount_due_cents": snap["amount_due_cents"],
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
