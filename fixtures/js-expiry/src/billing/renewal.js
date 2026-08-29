// Billing renewal logic with a seeded time-bomb (JavaScript).
//
// FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground
// truth for the day-6 JS end-to-end run and for eval recall scoring.

const HARDCODED_CUTOFF = "2027-03-01"; // FIXME(legacy): 2027 migration deadline
const RENEWAL_WINDOW_MS = 30 * 86400000;
const PRICE_CENTS = 4900;

class Subscription {
  constructor(customerId, paidUntilIso) {
    this.customerId = customerId;
    this.paidUntil = paidUntilIso;
  }

  // TIME BOMB (class: expiry): wall-clock compare against a fixed date.
  isActive(now) {
    const clock = now || new Date();
    return (
      new Date(this.paidUntil) > clock &&
      new Date(HARDCODED_CUTOFF + "T00:00:00Z") > clock
    );
  }
}

function processRenewals(subs, now) {
  // Charges every subscription whose paid_until falls inside the window.
  const clock = now || new Date();
  const charges = [];
  for (const sub of subs) {
    if (
      new Date(sub.paidUntil) - clock < RENEWAL_WINDOW_MS &&
      sub.isActive(clock)
    ) {
      charges.push({
        customer: sub.customerId,
        amount_cents: PRICE_CENTS,
        charged_at: clock.toISOString(),
      });
    }
  }
  return charges;
}

module.exports = { Subscription, processRenewals, HARDCODED_CUTOFF };
