# Seeded bug fixture: py-dst
#
# A tiny "scheduling" package whose next_daily_meeting() advances a tz-aware
# 09:00 America/New_York meeting with timedelta(days=1) — fixed UTC-duration
# math. Green in winter; the scheduled hour drifts by one the moment the
# anchor crosses a DST fold: a Saturday-09:00 anchor walked +1d lands at
# Sunday 10:00 after spring-forward (2026-03-08).
#
# Expected Dilate behavior:
#   Scout finds SEAM kind=dst_arith at src/scheduling/meetings.py (the
#   timedelta(days=1) on a UTC instant).
#   The anchor is the run's own 09:00 New York wall time kept as a UTC
#   instant: warping to Sat Mar 7 walks +24h ACROSS the spring-forward fold,
#   so Sunday's 'daily 09:00' renders at 10:00 local — on_time flips
#   True->False and probe.is_dst flips False->True. Warping to Sun Mar 8 (the
#   walk no longer crosses a fold) is clean again. Executed divergence from
#   naive absolute-duration arithmetic, not from any literal date.

[project]
name = "py-scheduling-fixture"
version = "0.1.0"
requires-python = ">=3.9"
