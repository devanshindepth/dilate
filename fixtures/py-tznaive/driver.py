"""Fixture driver: observable state dump used by Warper runs.

Prints a JSON snapshot of order-stamping behavior under the CURRENT clock
(in whatever TZ the mission container runs). Divergences between snapshots
taken at the SAME frozen epoch under different container timezones are the
tz_naive finding: naive datetime.now() re-renders the instant per zone while
the code labels it UTC.

Note the deliberate asymmetry: the driver's own clock_now/stamp_hour use the
aware clock (shim contract: tz argument wins), while stamp_order() inside the
fixture reads NAIVE now() — whose wall rendering follows the container TZ.
"""

import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, "src")

from orders.stamps import day_rolled_over, stamp_order  # noqa: E402


def main() -> None:
    now = datetime.now(timezone.utc)
    stamp = stamp_order("order-0001")
    snapshot = {
        "clock_now": now.isoformat(),
        "container_tz": os.environ.get("TZ", "(unset)"),
        # What the naive read rendered (parsed back out of the stamp):
        "stamped_at": stamp["stamped_at"],
        "stamped_utc": stamp["stamped_utc"],
        "stamp_hour": int(stamp["stamped_at"][11:13]),
        "stamp_date": stamp["stamped_at"][:10],
        # Business decision riding the NAIVE clock:
        "night_batch": day_rolled_over(),
    }
    print(json.dumps(snapshot, indent=2))


if __name__ == "__main__":
    main()
