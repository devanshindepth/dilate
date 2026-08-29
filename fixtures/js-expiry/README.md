# Seeded bug fixture: js-expiry

A tiny Node "billing" package containing one canonical JS time-bomb: a
subscription whose `paid_until` and a hardcoded renewal cutoff date are
compared against `new Date()` (wall clock). Green all year; detonates at the
hardcoded boundary.

Expected Dilate behavior:

- Scout finds SEAM kind=expiry at `src/billing/renewal.js` (`new Date('2027-…')`
  literal inside comparisons) plus tz_naive seeds at `new Date()` /
  `Date.now` call sites.
- A baseline run today passes; a warp past the cutoff flips `isActive()` and,
  worse, `processRenewals()` double-charges across the boundary.
