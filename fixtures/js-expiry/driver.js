// Fixture driver: observable state dump used by Warper runs (Node).
//
// Prints a JSON snapshot of billing behavior under the CURRENT clock. The
// Warper runs this at T0 (baseline) and at boundary instants; divergences
// between snapshots are findings.

const { Subscription, processRenewals } = require("./src/billing/renewal.js");

function main() {
  const subs = [
    new Subscription("cust-001", "2030-01-01T00:00:00Z"), // long-lived, active
    new Subscription("cust-002", "2026-09-01T00:00:00Z"), // inside renewal window near warp targets
  ];
  const charges = processRenewals(subs);
  const snapshot = {
    clock_now: new Date().toISOString(),
    active_flags: Object.fromEntries(subs.map((s) => [s.customerId, s.isActive()])),
    paid_until: Object.fromEntries(subs.map((s) => [s.customerId, s.paidUntil])),
    charges,
    total_charged_cents: charges.reduce((n, c) => n + c.amount_cents, 0),
  };
  console.log(JSON.stringify(snapshot, null, 2));
}

main();
