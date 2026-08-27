# Seeded bug fixture: py-calendar
#
# A tiny "invoices" package that computes the next invoice date with
# .replace(month=+1). For a Jan-31 paid_through date the replace raises
# (Feb 31 does not exist); the catch clamps to Feb 28. The customer's invoice
# day silently slides from the 31st to the 28th — no exception escapes, the
# billing contract just breaks at a pure calendar boundary.
#
# Expected Dilate behavior:
#   Scout finds SEAM kind=calendar_math at src/invoices/cycles.py
#   (.replace(month=...), two call sites).
#   Warping 2027-01-31 -> 2027-02-01 flips next_invoice_date
#   2027-02-28 -> 2027-03-01, cycle_day_preserved False -> True, and
#   clamp_applied True -> False — an executed divergence at month-end.

[project]
name = "py-invoices-fixture"
version = "0.1.0"
requires-python = ">=3.9"
