# Seeded bug fixture: py-expiry
#
# A tiny "billing" package containing one canonical time-bomb: a subscription
# whose paid_until is compared against the wall clock with a hardcoded renewal
# cutoff date. Green all year; detonates at the hardcoded boundary.
#
# Expected Dilate behavior:
#   Scout finds SEAM kind=expiry at src/billing/renewal.py (paid_until compare,
#   HARDCODED_CUTOFF literal).
#   A baseline run today passes; a warp past the cutoff flips is_active() and,
#   worse, process_renewals() double-charges across the boundary.

[project]
name = "py-billing-fixture"
version = "0.1.0"
requires-python = ">=3.9"
