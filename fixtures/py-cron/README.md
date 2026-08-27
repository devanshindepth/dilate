# Seeded bug fixture: py-cron
#
# A tiny "jobs" package whose nightly CRON "0 2 * * *" is evaluated against
# the container's UTC wall clock while the business promise is 02:00
# America/New_York wall time. The batch fires seven hours off-target, and the
# size of that error changes across a DST fold: 02:00 UTC is 21:00-05:00
# (EST) but 22:00-04:00 (EDT) — the fold itself moves the drift by an hour.
#
# Expected Dilate behavior:
#   Scout finds SEAM kind=sched_drift at src/jobs/nightly.py (cron literal).
#   Freezing 2026-11-01T02:00:00Z fires the batch at ny_local_hour=22 with
#   drift_hours=20 (EDT); freezing the same wall time after the fold
#   (2026-12-01T02:00:00Z) shows drift_hours=19 (EST). fired_this_tick also
#   flips as warps land on/off the top-of-hour — executed divergence.

[project]
name = "py-jobs-fixture"
version = "0.1.0"
requires-python = ">=3.9"
