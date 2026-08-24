// Dilate library-level clock shim (JavaScript/Node).

// Loaded via NODE_OPTIONS="--require /opt/dilate/shims/dilate-shim.js".
// Re-points Date.now / new Date / Date constructor at the virtual clock
// described by DILATE_EPOCH / DILATE_MODE / DILATE_RATE.
//
// Contract: if DILATE_EPOCH is set we MUST activate or fail loudly — a warped
// run that silently uses the wall clock violates CONTEXT.md hard rule 2.

(function () {
  "use strict";

  var EPOCH = process.env.DILATE_EPOCH;
  if (!EPOCH) return; // unwarped run — stay inert

  try {
    var BASE = Date.parse(EPOCH);
    if (Number.isNaN(BASE)) throw new Error("unparseable DILATE_EPOCH: " + EPOCH);
    var MODE = process.env.DILATE_MODE || "fixed";
    var RATE = parseFloat(process.env.DILATE_RATE || "1");
    var T0 = process.hrtime.bigint();

    function virtualNowMs() {
      if (MODE === "flow") {
        var elapsedSec = Number(process.hrtime.bigint() - T0) / 1e9;
        return BASE + elapsedSec * RATE * 1000;
      }
      return BASE;
    }

    var RealDate = Date;

    function DilateDate(a, b, c, d, e, f, g) {
      if (!(this instanceof DilateDate)) {
        // Called as a function: must return a string, like real Date().
        return new RealDate(virtualNowMs()).toString();
      }
      switch (arguments.length) {
        case 0:
          return new RealDate(virtualNowMs());
        case 1:
          return new RealDate(a);
        case 2:
          return new RealDate(a, b);
        case 3:
          return new RealDate(a, b, c);
        case 4:
          return new RealDate(a, b, c, d);
        case 5:
          return new RealDate(a, b, c, d, e);
        case 6:
          return new RealDate(a, b, c, d, e, f);
        default:
          return new RealDate(a, b, c, d, e, f, g);
      }
    }

    DilateDate.prototype = RealDate.prototype;
    // Copy only the static methods we keep; 'length'/'name' are read-only on
    // functions and must never be assigned.
    DilateDate.now = function () { return virtualNowMs(); };
    DilateDate.parse = RealDate.parse.bind(RealDate);
    DilateDate.UTC = RealDate.UTC.bind(RealDate);

    globalThis.Date = DilateDate;

    process.stderr.write(
      "[dilate-shim] ACTIVE epoch=" + EPOCH + " mode=" + MODE + " rate=" + RATE + "\n"
    );
  } catch (err) {
    process.stderr.write("[dilate-shim] FAILED to activate: " + err + "\n");
    throw err; // fail LOUD, never silently
  }
})();
