// Fixture driver: observable state dump used by Warper runs (Node).
//
// Prints a JSON snapshot of order-stamping behavior under the CURRENT clock.
// Divergences between snapshots taken at the SAME frozen epoch are the
// tz_naive finding: local-clock business decisions flip while the ISO stamp
// stays fixed.

const { stampOrder, dayRolledOver } = require("./src/orders/stamps.js");

function main() {
  const now = new Date();
  const stamp = stampOrder("order-0001");
  const snapshot = {
    clock_now: now.toISOString(),
    container_tz: process.env.TZ || "(unset)",
    stamped_at: stamp.stamped_at,
    stamped_utc: stamp.stamped_utc,
    // Business decision riding the LOCAL clock:
    night_batch: dayRolledOver(),
  };
  console.log(JSON.stringify(snapshot, null, 2));
}

main();
