// Order stamping with a seeded tz-naive bug (JavaScript).
//
// FIXTURE — intentionally buggy. Do not "fix" this file; it is the ground
// truth for the day-6 tz_naive warp scenario and for eval recall scoring.

function stampOrder(orderId) {
  // TIME BOMB (class: tz_naive): the wall-clock Date is sliced into a
  // "UTC-looking" stamp via string ops on the LOCAL rendering, so the stored
  // instant shifts by the local UTC offset. The same physical moment is
  // stamped up to 24h apart depending on which container timezone the code
  // happens to run in.
  const now = new Date(); // local wall clock
  return {
    order_id: orderId,
    stamped_at: now.toISOString().slice(0, 19),
    // mislabel: local-rendered fields presented as UTC:
    stamped_utc: now.toISOString().slice(0, 19) + "Z",
    stamp_hour_local: now.getHours(),
    stamp_date_local:
      now.getFullYear() + "-" +
      String(now.getMonth() + 1).padStart(2, "0") + "-" +
      String(now.getDate()).padStart(2, "0"),
  };
}

// Business decision riding the LOCAL clock: "night" batch cutoff at 06:00.
function dayRolledOver(now) {
  const clock = now || new Date();
  return clock.getHours() < 6;
}

module.exports = { stampOrder, dayRolledOver };
