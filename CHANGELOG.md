# Changelog 📋

## [Unreleased]
### Added
- **Control Room GUI (`dilate-console`) v0.2 — production-hardened**: zero-
  dependency local web console over the temporal ledger — overview dashboard,
  executed-finding browser with baseline-vs-warped evidence diffs and Rule-2
  clock-proof tables, Scout seam map, per-stage cost dashboard, and
  approval-gate queue with named-human decisions (`Approve`/`Reject`) plus the
  permanent audit trail. All reads come from the ledger/findings/artifacts
  files; both mutations call straight into `dilate_pipe.gate`, so the UI
  cannot bypass Rule 3. Launch: `python -m dilate_console` (loopback-only,
  port 8618).
### Hardened (v0.2)
- Security headers + per-request nonce CSP (`default-src 'none'`); inline JS
  handlers removed (delegated events) and asserted by test.
- Loopback-only binding enforced; non-loopback hosts require explicit
  `--allow-remote`.
- `GET /api/health` liveness probe; proper `404`/`405 (+ Allow)` semantics;
  JSON errors everywhere; 64 KiB body cap; `?limit=` cap on findings dumps.
- Client resilience: 8 s fetch timeouts, error banner with retry, gentle
  15 s live refresh of overview/approvals that never interrupts editing.
- Friendly startup failures (port in use, bad host) with exit code 2;
  `--access-log`, `--version`, `[project.scripts]` entry point.
### Tests
- Console suite grown to 33 tests (data, API, gate wiring, hardening);
  combined repo suite 256 green.

## [0.1.0] - 2026-08-30
### Added
- **Clock Engine**: FastMCP virtual clock server with `clock_warp`, `clock_step`, `clock_set_tz`, and `exec_cmd`.
- **Dual-Layer Shims**: libc interception via `libfaketime` + language shims (`sitecustomize.py` and `js_require.js`).
- **Scout Scanner**: AST-based clock seam extractor across 5 canonical bug classes (expiry, dst_arith, tz_naive, calendar_math, sched_drift).
- **Cartographer & Harness Builder**: Semantic hypothesis clustering and automated sandbox manifest synthesis.
- **Warper & Reducer**: Dual-run execution engine at $T_0$ and $T'$ with observable state snapshot diffing.
- **Temporal Ledger**: Persistent SQLite storage with re-run delta tracking (defused / regressed / new).
- **TrueForge Subagent Wiring**: 6 context-isolated subagent definitions and human approval gate enforcement.
- **Evaluation Benchmark**: Golden corpus calibrated on MSR 2025 date/time study (100% recall, 0 false headlines).
- **Scribe Reporter & CLI**: Markdown report generator, repro Makefile synthesis, and unified `dilate` CLI.
