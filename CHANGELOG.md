# Changelog 📋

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
