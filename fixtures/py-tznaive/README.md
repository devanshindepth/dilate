# Seeded bug fixture: py-tznaive
#
# A tiny "orders" package that stamps orders with naive datetime.now() and
# then labels the naive wall time as UTC. The stored instant therefore depends
# on the container timezone: the same frozen epoch stamped under
# Pacific/Kiritimati (UTC+14) vs Pacific/Midway (UTC-11) differs by a full day.
#
# Expected Dilate behavior:
#   Scout finds SEAM kind=tz_naive at src/orders/stamps.py (naive now()).
#   The stamp mislabels naive wall time as UTC (stamped_utc), and the
#   business-day cutoff rides the same naive clock: warping from 06:15Z
#   (night_batch False — the 06:00 cutoff has passed) back to 05:45Z flips
#   night_batch True and rewrites the order's stamped hour — an executed
#   divergence on the tz-naive seam, with the shim contract keeping the wall
#   rendering deterministic across sweeps.

[project]
name = "py-orders-fixture"
version = "0.1.0"
requires-python = ">=3.9"
