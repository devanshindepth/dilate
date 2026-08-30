# Dilate — Project Context

**Read this first.** This file is the shared working memory for every human and
agent that touches this repo. It states what Dilate is, what stage the build is
at, and which decisions are binding.

---

## What Dilate does (one paragraph)

Dilate is an autonomous QA engineer whose superpower is time travel. Point it at
a repository and it: (1) maps every *clock seam* — expiry checks, cron
schedules, timezone conversions, calendar math; (2) builds a runnable harness
around each seam inside a disposable Docker sandbox; (3) **warps the virtual
clock** across DST folds / leap days / month ends / hardcoded expiries,
executing the code on both sides of each boundary; (4) files findings only when
two executed runs at different clock positions produce divergent observable
behavior; (5) stops at a **human approval gate** before any external action
(PRs, comments, notifications). A persistent SQLite **temporal ledger**
remembers prior runs so re-runs report defused / regressed / new bombs.

## Why it exists

- Time-bomb bugs (green today, detonating later) are real and recurring — e.g.
  Mozilla Servo's CI broke in 2026 on a test with a hardcoded 2026 expiry.
- The MSR 2025 study *"It's About Time"* analyzed 151 real date/time bugs and
  named automated detection as open future work. That dataset is our calibration
  target; nobody shipped the tool.
- Existing tools are passive: `freezegun` / `libfaketime` freeze clocks but wait
  for humans to aim them; CodeQL date-bug prototypes drown in false positives;
  fuzzers mutate inputs but don't understand calendar boundaries. **Nobody aims
  the frozen clock autonomously.** Verified across five adversarial search
  rounds (Aug 23–24, 2026).

## Hard rules (binding)

1. **No finding without executed proof.** Static suspicion → low-confidence
   ledger row (`status='open'`), never a headline finding. Headlines require a
   baseline run at T₀ and a warped run at T′ with divergent observable output.
2. **A warped run must never masquerade as a real-time run.** Any mission that
   silently falls back to wall clock marks itself `INVALID_CLOCK`.
3. **Approval gate.** Writing `dilate.report.md` locally and running things
   inside ephemeral sandboxes are auto-allowed. Pushing branches, opening PRs,
   commenting on issues, notifying anyone — require recorded human approval.
   Anything outside the target repo is hard-blocked.
4. **Context isolation between stages.** Subagents pass artifacts via files
   (`seams.json`, `hypotheses.jsonl`, `findings/*.json`), never by stuffing raw
   scan output into prompts. Oversized outputs go to files — TrueForge-style.
5. **Walk-before-run.** The pipeline must work end-to-end with hand-written
   hypotheses before any stage's agent-generated version replaces it.

## Architecture in one screen

```
TrueForge server ── orchestrates 6 context-isolated subagents:
  Scout        tree-sitter seam extraction      → artifacts/seams.json
  Cartographer semantic hypotheses + instants   → artifacts/hypotheses.jsonl
  Harness Bldr makes hypotheses runnable         → missions/M-*/manifest.yaml
  Warper       baseline T₀ + warped T′ runs      → missions/M-*/runs/*.json
  Reducer      minimal repro + classification    → findings/F-*.json
  Scribe       dilate.report.md (+ gated PRs)
Custom MCP server "dilate-clock" (FastMCP, stdio):
  clock.warp / clock.step / clock.set_tz / exec / snapshot.take /
  sandbox.create / sandbox.destroy
Clock control = libfaketime (LD_PRELOAD) + language shims (sitecustomize.py /
NODE_OPTIONS=--require), both driven by DILATE_EPOCH / DILATE_RATE env vars.
Temporal ledger: SQLite (runs, seams, hypotheses, missions, findings, approvals).
```

## The five bug classes (v1 scope — Python + JavaScript only)

| # | Class | Example |
|---|---|---|
| 1 | `expiry` time-bomb literals | hardcoded cert/flag/paid_until dates |
| 2 | `dst_arith` | `timedelta(hours=24)` across spring-forward |
| 3 | `tz_naive` construct/parse | naive `datetime.now()`, ISO string `.slice()` |
| 4 | `calendar_math` | `.replace(day=31)` landing on Feb 30 |
| 5 | `sched_drift` | cron in UTC vs intended local; missed/double fires |

## Current status

- [x] Plan written (see `docs/PLAN.md`)
- [x] Day 1 — scaffold, sandbox image, clock control (faketime + shim), FastMCP server ✅
- [x] Day 2 — Scout scanner (`dilate_scan`) with 5 AST bug-class detectors + CLI ✅
- [x] Day 3 — Cartographer + Harness Builder + Warper + Reducer E2E pipeline on `fixtures/py-expiry` ✅
- [x] Day 4 — Dynamic warp scenarios and fixtures for all 5 canonical bug classes ✅
- [x] Day 5 — TrueForge subagents, SQLite temporal ledger persistence, human approval gates ✅
- [x] Day 6 — JS support + MSR-151 calibrated golden corpus benchmark + Scribe reporter ✅
- [x] Day 7 — Unified CLI, cost dashboard, interactive demo (`py-billing`), docs & v0.1 release ✅ 223 tests

## Day-7 lessons (do not relearn these)

- CPython imports `sitecustomize` by bare name — the shim FILE must be named
  `sitecustomize.py` (a `python_sitecustomize.py` copy is silently inert).
- `datetime.datetime = X` fails: classes are immutable. Patch the MODULE
  attributes (`datetime.datetime`, `datetime.date`, `time.time`) instead.
- sitecustomize import errors are non-fatal warnings (exit code stays 0).
  The shim therefore `os._exit(86)`s when activation fails while
  DILATE_EPOCH is set — Rule 2 depends on this.
- POSIX TZ strings invert signs and omit explicit '+': UTC+05:30 →
  `<+0530>-5:30`, UTC−8 → `<-0800>8`, UTC → `<+0000>0`.
- Windows Python needs the `tzdata` pip package for zoneinfo; Debian images
  need the `tzdata` apt package. Both are declared.
- Docker Desktop cold start on this host can break container DNS for ~1 min;
  probe with `docker run --rm python:3.12-slim getent hosts deb.debian.org`.
- Console GUI (post-v0.1): lives in `console/` as its own editable package;
  the server hot-reloads `index.html` but NOT Python modules — restart
  `python -m dilate_console` after touching `server.py`/`data.py`.

## Environment notes

- Host: Windows 10, git-bash shell. Use POSIX syntax; native tools need
  forward-slash paths (`D:/coding/dilate`).
- Docker Desktop must be running for anything sandbox-related
  (`docker info` to check).
- Python toolchain: use `uv` to create `.venv`; do NOT rely on the global
  Hermes venv.
- Known limitation (documented, accepted for v1): statically-linked Go binaries
  bypass libc, so libfaketime can't warp them. Python + JS are in scope.

## Out of scope for v1 (YAGNI — do not add)

Java/Go support · auto-fix generation beyond suggestion stubs · prod-system
tracing · Windows/macOS host quirks · monorepo performance tuning.
(GUI is NO LONGER on this list: the `console/` control room is in scope and
production-supported. It stays a focused control room — not a dashboard
framework.)
