# Seeded bug fixture: js-tznaive

A tiny Node "orders" package with a seeded tz-naive bomb: an order stamp built
from the LOCAL wall-clock `Date` (via `getHours()` and string slicing) yet
presented as UTC. The `night_batch` business decision rides the same local
clock with a 06:00 cutoff.

Expected Dilate behavior:

- Scout finds SEAM kind=tz_naive at `src/orders/stamps.js` (`new Date()`).
- Warping from a post-cutoff instant back to a pre-06:00 instant flips
  `night_batch` while the frozen ISO fields stay pinned — the batch decision
  depends on where the container's wall clock was rendered, not on the
  absolute time.
