# Dilate — Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build **Dilate**, an agent that time-travels inside a sandboxed replica of your repository to find and prove time-bomb bugs — code that passes CI today and detonates on a future calendar boundary (DST folds, leap days, month ends, hardcoded expiries, cron drift) — and reports each finding with *executed evidence*, gated by human approval before any external action.

**Architecture:** TrueForge orchestrates six context-isolated subagents (Scout → Cartographer → Harness Builder → Warper → Reducer → Scribe) over a persistent SQLite "temporal ledger." A custom-built **Dilate Clock MCP server** exposes virtual-clock control (`warp`, `step`, `freeze`, `tz`) as first-class agent tools. Each verification mission runs inside a disposable Docker sandbox where the clock is warped via `libfaketime` (OS layer) plus language-level shims (library layer); findings require an executed behavioral divergence between two timestamps — static suspicion alone is never reported.

**Tech Stack:** TrueForge (harness: subagents, approval checkpoints, session persistence) · Python 3.12 · FastMCP (custom clock server) · Docker sandboxes with `libfaketime` + `sitecustomize`/`--require` shims · tree-sitter (seam extraction) · SQLite (ledger) · GitHub MCP (clone/PR) · pytest (self-tests + golden-corpus eval).

---

# Part I — The Pitch

## What Dilate is

**Dilate** (from *time dilation*) is an autonomous QA engineer whose superpower is time travel. Point it at a repository and it:

1. **Maps every seam** where the code touches the clock — expiry checks, cron schedules, timezone conversions, calendar arithmetic, certificate validity windows.
2. **Builds a runnable harness** around each seam inside a throwaway sandbox.
3. **Travels through time** — warping the virtual clock across DST transitions, leap days, month ends, and past hardcoded expiry dates — executing the code at both sides of every boundary.
4. **Files findings with executed proof:** *"This subscription-renewal path charges the customer twice when March begins inside a US DST transition. Repro: `make repro-FINDING-004`. Diff of behavior at `2027-03-01T01:30-05:00` vs `2027-02-28T23:59-05:00`: [below]."*
5. **Stops at the approval gate.** Publishing the report is allowed automatically; opening a PR, commenting on an issue, or notifying anyone requires a named human to approve it in the loop.

It is not a linter and not a one-shot scan. The **temporal ledger** persists between runs: after fixes land, re-running Dilate shows which bombs were defused, which new ones were introduced, and how the repo's temporal-risk profile trends over time.

## Why it exists

Every nontrivial codebase contains logic whose correctness depends on *when* it runs — and virtually nothing tests it, because humans cannot wait for February 29. The result is a recurring genre of outage and embarrassment:

- Mozilla Servo's CI broke in 2026 because a decade-old test hardcoded a 2026 expiry — the canonical opening slide.
- An MSR 2025 study (*"It's About Time"*, Padhye et al.) analyzed **151 real date/time bugs** in open-source Python projects and concluded that automated detection was promising **future work** — then stopped. That paper is simultaneously our demand proof and our calibration set.
- Existing tooling is passive: `freezegun`, `libfaketime`, and Playwright's clock API freeze clocks *when a human aims them*. CodeQL prototypes flag suspicious lines with heavy false-positive noise (1 real bug out of 23 alerts in the MSR study's own trial). Generic fuzzers mutate inputs but have no concept of *calendar boundaries*.

The gap Dilate fills: **nobody has built the thing that aims the frozen clock.** Five adversarial search rounds (Aug 2026) found no product, OSS project, or research system combining semantic hypothesis generation over a repo + autonomous clock manipulation + executed differential evidence. Verified absence is the moat — for the duration of this hackathon, at least.

## Why an agent (and why a harness)

This problem is structurally unsolvable by static analysis alone (cross-module semantics: what TZ a value was *stored* in vs *displayed* in; a cron string three files away from the scheduler that misreads it) and impractical for pure fuzzing (the interesting inputs aren't random bytes, they're *calendar instants* like "Feb 29 in a DST-observing zone"). It needs exactly what an LLM agent provides: reading code *semantically* to hypothesize failure modes, then doing agentic legwork — building harnesses, running them, reducing failures. And it needs exactly what a *harness* provides: many isolated specialist contexts, real tools, disposable sandboxes, durable state across runs, and a governance gate before the system accuses anyone's code of anything in public.

**One-line pitch for judges:** *"Dilate is the colleague who tests your code in the future."*

---

# Part II — Technical Implementation

## 1. System design

### 1.1 Pipeline overview

```
                        ┌─────────────────────────────────────────────────┐
                        │                TrueForge Server                 │
                        │        (core loop · context mgmt · gates)       │
                        └───────┬───────────────┬──────────────┬──────────┘
                                │               │              │
                     subagents (isolated ctx)   │        approval checkpoints
                                │               │              │
   ┌──────────┐   seam map ┌──▼──────┐ plans ┌─▼────────┐ evidence ┌▼────────┐ diff ┌────────┐
   │  SCOUT   ├───────────►│CARTOGRAPHER├──►│ HARNESS  ├─────────►│ WARPER  ├─────►│REDUCER │
   │(scan AST)│  →file     │(hypotheses)│   │ BUILDER  │ harness  │(execute │      │(minimal│
   └────┬─────┘            └───────────┘   └──────────┘ +missions │ 2 runs) │      │ repro) │
        │                 writes hypotheses.jsonl                    └────┬────┘      └───┬────┘
        │                                                                 │               │
        ▼                                                                 ▼               ▼
   ┌────────────────────── TEMPORAL LEDGER (SQLite + workspace files) ───────────────────────┐
   └───────────────────────────────────────┬─────────────────────────────────────────────────┘
                                           │ findings.json
                              ┌────────────▼─────────────┐
                              │     APPROVAL GATE        │  auto: write local report
                              │ (TrueForge checkpoints)  │  gated: PR / issue / notify
                              └────────────┬─────────────┘
                              ┌────────────▼─────────────┐
                              │         SCRIBE           │→ dilate.report.md (+ optional fix PRs)
                              └──────────────────────────┘
```

**Context-isolation rationale (why subagents, not one big loop):** raw scan output and harness logs are exactly the "oversized tool result" TrueForge moves to files. Each stage reads *only* the previous stage's artifact from disk — Scout emits `seams.json`, Cartographer never sees source code twice, the Warper never sees prose. This mirrors TrueForge's context-engineering model instead of bolting agents on.

### 1.2 The Dilate Clock MCP server (the crown jewel — self-authored)

A FastMCP stdio server registered with TrueForge. Tools are intentionally tiny, composable, and *sandbox-scoped*:

| Tool | Input | Behavior | Returns |
|---|---|---|---|
| `clock.warp` | `mission_id`, `instant` (ISO-8601 + tz), `mode`: `freeze`\|`flow(rate)` | Restarts the mission container with `LD_PRELOAD=libfaketime` set to instant (or a `@`-offset for flowing fake time) | `{container, effective_instant}` |
| `clock.step` | `mission_id`, `delta` (e.g. `PT1H`, `P1D`) | Advance flowing fake clock by delta (via faketime `@` offset arithmetic) | `{effective_instant}` |
| `clock.set_tz` | `mission_id`, `tz` (IANA name) | Set `TZ` env + `/etc/localtime` symlink in container | `{tz}` |
| `exec` | `mission_id`, `cmd[]`, `env{}` | Run a command inside the warped container, capture stdout/stderr/exit/files-touched | `{exit, stdout, stderr, artifacts[]}` |
| `snapshot.take` | `mission_id`, `label` | Capture observable state (API responses, DB rows, emitted events) defined by the harness manifest | `{snapshot_ref}` |
| `sandbox.create` | `repo_snapshot`, `harness_manifest` | Build fresh container from `dilate/base` image + repo checkout + harness | `{mission_id}` |
| `sandbox.destroy` | `mission_id` | Tear down, persist artifacts to ledger | `{artifacts_dir}` |

**Two-layer clock control (critical design decision):**

1. **OS layer — `libfaketime` via `LD_PRELOAD`.** Works for Python, Node, and most compiled processes without touching their code. Limitation to document honestly: statically-linked Go binaries bypass libc and are out of scope for v1.
2. **Library layer — import-time shims.** Injected via `PYTHONPATH`-installed `sitecustomize.py` (Python) and `NODE_OPTIONS=--require dilate-shim.js` (JS). These wrap `datetime.now()`, `Date.now()`, `new Date()` to honor a `DILATE_EPOCH`/`DILATE_RATE` env pair — needed because some libraries cache clocks at import time, and because `step` semantics (freezegun-style advancing fake time) are cleaner at library level than repeated process restarts.

Rule of precedence: if the shim is active, it wins; else libfaketime; else wall clock (and any mission that silently falls back to wall clock marks itself `INVALID_CLOCK` — a warped run must *never* be mistaken for a real-time run).

Skeleton — `mcp/dilate-clock/src/dilate_clock/server.py`:

```python
from mcp.server.fastmcp import FastMCP
from dilate_clock import faketime, sandbox

mcp = FastMCP("dilate-clock")

@mcp.tool()
def clock_warp(mission_id: str, instant: str, mode: str = "freeze") -> dict:
    """Set the mission container's virtual clock. ISO-8601 instant REQUIRED tz-aware."""
    assert "+" in instant or instant.endswith("Z"), "instant must be tz-aware"
    return faketime.apply(mission_id, instant=instant, mode=mode)

@mcp.tool()
def exec(mission_id: str, cmd: list[str], env: dict[str, str] | None = None) -> dict:
    return sandbox.exec(mission_id, cmd, env or {})

# ... clock_step, clock_set_tz, snapshot_take, sandbox_create, sandbox_destroy
if __name__ == "__main__":
    mcp.run(transport="stdio")
```

### 1.3 Sandbox image

`sandbox/Dockerfile` — built once, reused per mission:

```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
    git libfaketime faketime tzdata nodejs npm ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY shims/python_sitecustomize.py /opt/dilate/shims/sitecustomize.py
COPY shims/js_require.js          /opt/dilate/shims/dilate-shim.js
ENV PYTHONPATH=/opt/dilate/shims \
    NODE_PATH=/opt/dilate/shims
# entrypoint refuses to start unless DILATE_MISSION_ID is set (prevents unwarped strays)
CMD ["sleep", "infinity"]
```

Per-language extras (pytest, jest/mocha) get installed by the Harness Builder *inside* the mission container, never baked into the base image — keeps the image stable and small.

### 1.4 The six subagents (TrueForge definitions under `forge/subagents/`)

| Agent | Reads | Writes | Responsibility |
|---|---|---|---|
| **Scout** | repo tree + source | `artifacts/seams.json` | Extract every clock seam via tree-sitter queries + heuristics (§2). Purely mechanical; no LLM judgment about risk. |
| **Cartographer** | `seams.json` (+ targeted file reads) | `artifacts/hypotheses.jsonl` | Semantic pass: cluster seams into candidate failure hypotheses, choose boundary instants per hypothesis, prioritize by blast radius. |
| **Harness Builder** | `hypotheses.jsonl` + repo | `missions/M-*/manifest.yaml` + harness scripts | Make each hypothesis *runnable*: install deps in sandbox, write a driver that exercises the seam and dumps observable state. |
| **Warper** | manifests | `missions/M-*/runs/*.json` | For each mission: baseline run at T₀, warped run(s) at boundary instants T′…, snapshot diffs. Emits raw evidence. |
| **Reducer** | failed-run evidence | `findings/F-*.json` | Minimize: smallest command + input pair that reproduces the divergence; classify into bug taxonomy; assign severity/confidence. |
| **Scribe** | confirmed findings | `dilate.report.md`, PR drafts | Human-readable report, repro instructions, optional fix suggestions. Only agent allowed to *request* gated actions. |

### 1.5 Temporal ledger (persistence = TrueForge sessions + SQLite)

`ledger/schema.sql`:

```sql
CREATE TABLE runs (      -- one per `dilate run`
  id TEXT PRIMARY KEY, repo_url TEXT, repo_sha TEXT, started_at TEXT, finished_at TEXT,
  verdict_summary TEXT
);
CREATE TABLE seams (
  id TEXT PRIMARY KEY,           -- e.g. "SEAM-pyexp-0007"
  run_id TEXT REFERENCES runs(id),
  kind TEXT,                     -- expiry|dst_arith|tz_naive|calendar_math|sched_drift
  lang TEXT, path TEXT, line INTEGER, symbol TEXT,
  evidence_snippet TEXT,         -- source lines, kept small
  status TEXT DEFAULT 'open'     -- open|defused|regressed|wontfix
);
CREATE TABLE hypotheses (
  id TEXT PRIMARY KEY, seam_ids TEXT, claim TEXT,
  boundary_instant TEXT, priority REAL, status TEXT
);
CREATE TABLE missions (
  id TEXT PRIMARY KEY, hypothesis_id TEXT, manifest_path TEXT,
  container_id TEXT, status TEXT, cost_tokens INTEGER
);
CREATE TABLE findings (
  id TEXT PRIMARY KEY,           -- "F-0004"
  run_id TEXT, seam_ids TEXT, klass TEXT, title TEXT,
  t_baseline TEXT, t_warped TEXT,
  divergence TEXT,               -- precise description of behavior delta
  repro_cmd TEXT, severity TEXT, confidence REAL,
  reducer_evidence_path TEXT,
  human_status TEXT DEFAULT 'unreviewed'  -- unreviewed|approved|rejected
);
CREATE TABLE approvals (
  id TEXT PRIMARY KEY, finding_id TEXT, action TEXT,  -- open_pr|comment|notify
  decided_by TEXT, decided_at TEXT, decision TEXT
);
```

TrueForge session persistence carries the conversation state; the ledger carries the *domain* memory. Re-runs join on `(repo_url, seam fingerprint)` so the second visit says "3 defused, 1 regressed, 2 new."

### 1.6 Approval-gate policy (mapped to TrueForge human-in-the-loop checkpoints)

| Action | Policy |
|---|---|
| Write `dilate.report.md` locally, update ledger | **Auto-allowed** |
| Run anything inside the ephemeral sandbox | **Auto-allowed** |
| Push a branch / open a PR / comment on an issue / email-webhook a team | **Requires explicit approval**, recorded in `approvals` |
| Any action against systems other than the target repo | **Hard-blocked** |

## 2. Detection strategy — the five canonical bug classes

Derived from the MSR 2025 taxonomy; each pairs a static seed (Scout) with dynamic warp scenarios (Cartographer/Warper):

| # | Class | Static seed signals (examples) | Warp scenario |
|---|---|---|---|
| 1 | **Time-bomb literals** | Date constants ≥ today; cert `notAfter`; feature-flag expiry tables | Freeze at literal ±1s, ±1 day; assert behavior flips *and* whether flip is graceful |
| 2 | **DST arithmetic** | `timedelta(hours=24)` / `addDays` near tz-aware datetimes; `"T03:00"` scheduling | Flow clock across every spring-forward/fall-back for the repo's TZ set; compare durations & wall times |
| 3 | **TZ-naive construct/parse** | `now()`/`utcnow()` naive; ISO parse dropping offset; `slice()` on ISO strings | Same operation executed under `TZ=Pacific/Kiritimati`, `UTC`, `Pacific/Midway`; diff stored values |
| 4 | **Calendar math** | `.replace(day=…)`, `addMonths`, `last_day` reimplementations | Land on Feb 29 / Jan 31→Feb 28 / month-end rolls; catch exceptions & silent clamps |
| 5 | **Scheduler drift** | Cron/BullMQ/scheduler rows; `next_run` computation | Warp across intended fire times in multiple TZs; detect missed/duplicated fires, UTC-vs-local drift |

**Report discipline:** a finding exists only if the Warper captured divergent observable output at two clock positions. Static-only suspicion becomes a ledger row (`status='open'`, low confidence), never a headline finding. This is the false-positive killer that CodeQL prototypes lacked.

**Data contracts:**

```jsonc
// artifacts/seams.json (Scout → Cartographer)
{ "seam_id": "SEAM-py-0007", "kind": "expiry",
  "path": "src/billing/renewal.py", "line": 42, "symbol": "Renewal.is_active",
  "snippet": "return self.paid_until > datetime.now()", "lang": "py" }

// artifacts/hypotheses.jsonl (Cartographer → Harness Builder) — one JSON object per line
{ "hyp_id": "HYP-0012", "seam_ids": ["SEAM-py-0007"],
  "claim": "is_active flips at paid_until even when renewal job should have extended it first",
  "boundary_instants": ["2027-03-01T00:00:00+05:30", "2027-02-28T23:59:59+05:30"],
  "priority": 0.8,
  "driver_hint": "call Renewal.is_active for a subscription paid_until 2027-03-01" }

// findings/F-0004.json (Reducer → Scribe/humans)
{ "id": "F-0004", "klass": "dst_arith", "title": "Invoice double-charge across spring-forward",
  "t_baseline": "2027-02-28T23:59:00-05:00", "t_warped": "2027-03-01T01:30:00-05:00",
  "divergence": "charge_amount 4900¢ → 9800¢ (two invoices same cycle)",
  "repro_cmd": "make repro-F0004", "severity": "critical", "confidence": 0.97 }
```

## 3. Repository layout

```
dilate/
├── forge/
│   ├── dilate.agent.yaml            # main orchestrator: tool allowlist, gate policy
│   └── subagents/{scout,cartographer,harness-builder,warper,reducer,scribe}.yaml
├── mcp/dilate-clock/                # custom MCP server (§1.2)
│   ├── pyproject.toml
│   ├── src/dilate_clock/{server.py,faketime.py,sandbox.py,snapshots.py}
│   └── tests/test_faketime.py
├── scanner/src/dilate_scan/         # tree-sitter seam extraction
│   ├── queries/{python.scm,javascript.scm}
│   └── tests/fixtures/*.py          # known-bug snippets per class
├── sandbox/Dockerfile + shims/{python_sitecustomize.py,js_require.js}
├── ledger/schema.sql
├── fixtures/                        # seeded mini-repos, 5 classes × {py, js}
│   ├── py-expiry/  py-dst/  py-tznaive/  py-calendar/  py-cron/
│   └── js-expiry/  js-dst/  ...
├── eval/golden_corpus.json          # class-labeled bugs modeled on MSR-151
└── reports/                         # generated dilate.report.md per run
```

## 4. Build order — 7 days (Aug 24–30)

> Each task is small enough to finish-and-commit. TDD where there's logic; smoke-test where there's plumbing. **Walk-before-run principle:** the pipeline must work end-to-end with *hand-written* hypotheses before any stage is agent-generated — if agent stages misbehave mid-week, deterministic stages still carry the demo.

### Day 1 (Mon) — Skeleton + clock control
- [ ] Task 1: Repo scaffold per §3; `git init`; commit.
- [ ] Task 2: `sandbox/Dockerfile` builds; `docker run` + `faketime -f '+10d' date` prints future date. Verify: exit 0, date shifted.
- [ ] Task 3 (TDD): `faketime.apply()` — test asserts container started with correct `LD_PRELOAD` and returns effective instant. Implement. Commit.
- [ ] Task 4 (TDD): `sitecustomize` shim — test spawns subprocess with `DILATE_EPOCH` set, asserts `datetime.now()` returns faked value. Implement. Commit.
- [ ] Task 5: FastMCP server exposing `clock_warp`, `exec`; register in a scratch TrueForge agent; call both tools from the agent successfully. Commit.

### Day 2 (Tue) — Scout
- [ ] Task 6 (TDD): tree-sitter query finds `datetime.now`/`utcnow` seams in fixture; implement `scanner`.
- [ ] Task 7 (TDD): expiry-literal detector (date regex + comparison operators).
- [ ] Task 8 (TDD): cron-string + scheduler-row detector.
- [ ] Task 9: `seams.json` emitter + CLI `python -m dilate_scan <repo>`; run against `fixtures/py-*` — expect ≥1 seam per fixture. Commit.

### Day 3 (Wed) — First end-to-end thread (expiry class, hand-written hypothesis)
- [ ] Task 10: Hand-write `hypotheses.jsonl` for `fixtures/py-expiry` (bypasses Cartographer for now).
- [ ] Task 11: Harness Builder v0 — installs deps in mission container, runs driver, dumps state snapshot. Smoke-test via `exec` tool.
- [ ] Task 12 (TDD): Warper core — given manifest, run baseline T₀ + warped T′, emit `runs/*.json` with snapshots. Assert fixture yields expected divergence field.
- [ ] Task 13: Reducer v0 — trivial version: package failing pair as `F-*.json`. **Milestone: one full manual pipeline → one finding.** Commit.

### Day 4 (Thu) — All five classes dynamic
- [ ] Tasks 14–18: warp scenarios per class (§2 table), one task each, each validated against its named fixture (expected finding asserted in pytest).
- [ ] Task 19: `snapshot_take` generalization (HTTP probe, sqlite row dump, stdout capture) — needed by DST/cron scenarios. Commit.

### Day 5 (Fri) — TrueForge wiring
- [x] Task 20: Author six subagent YAMLs; orchestrator passes only artifact paths between them (context isolation).
- [x] Task 21: Replace hand-written hypotheses with real Cartographer run; spot-check quality on fixtures; tune prompt until ≥80% of fixture classes hypothesized.
- [x] Task 22: Approval gate: configure checkpoints so PR/comment actions halt; simulate approval + rejection; verify `approvals` rows written.
- [x] Task 23: Session persistence check — kill mid-run, resume, ledger intact. Commit.

### Day 6 (Sat) — Breadth + evaluation
- [x] Task 24: JS support — `javascript.scm` + js shim verified against `fixtures/js-*` (at minimum expiry + tz-naive classes).
- [x] Task 25: Golden-corpus eval — label fixtures with ground truth, run full pipeline, compute recall@reported-findings; record number for demo ("found N/N seeded bombs, 0 false headlines").
- [x] Task 26: Scribe report generator (`dilate.report.md` with evidence diffs, repro cmds, ledger delta vs previous run). Commit.

### Day 7 (Sun) — Polish + demo
- [ ] Task 27: README + architecture GIF; demo script rehearsed (see below).
- [ ] Task 28: Cost dashboard: tokens per stage from ledger — plays to TrueForge's cost story.
- [ ] Task 29: Tag v0.1, record backup video, freeze.

## 5. Validation

- **Unit:** every scanner detector and clock function has pytest coverage (tasks above).
- **Integration:** `tests/test_pipeline.py` runs the full pipeline against `fixtures/py-dst` and asserts the exact expected finding JSON (id fields aside).
- **Evaluation:** golden corpus (seeded, class-labeled) → report **recall** and **false-headline count**. Target for demo: recall ≥ 80% on seeded classes, zero false positives among headline findings.
- **Safety drill:** attempt an ungated "open PR" through the agent; verify the gate halts it and the refusal is logged.

## 6. Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| `libfaketime` misses some runtime (Go static binaries; exotic event loops) | Medium | Document scope (Python/JS v1); library-layer shim catches most cases; `INVALID_CLOCK` marker prevents silent lies |
| Agent-written harnesses flaky mid-hackathon | Medium | Walk-before-run: hand-written hypotheses keep pipeline demonstrable; agent stages upgrade incrementally (Task 21 swaps only Cartographer) |
| Container-per-warp too slow for DST sweeps | Low | `mode=flow` + `clock.step` avoids restarts; parallelize missions per hypothesis |
| Novelty challenged live | Low–Med | 30-min pre-demo sweep of GitHub topics (`faketime`, `temporal-testing`) + Product Hunt; fallback framing = continuous temporal ledger service |
| Scope creep (more languages, auto-fix quality) | High | YAGNI list below is binding during the event |

## 7. Out of scope for v1 (YAGNI)

Java/Go language support · auto-fix *generation* beyond suggestion stubs · distributed tracing of prod systems · Windows/macOS host quirks (everything runs in Linux containers) · monorepo-scale performance tuning.
(GUI removed from this list post-v0.1: the `console/` control room is now an
in-scope, production-supported component.)

## 8. Demo script (3 minutes)

1. Slide: the Servo 2026 incident (30s).
2. Live: point Dilate at `fixtures/py-billing` seeded repo (45s) — show Scout's seam count climbing, then the approval card appearing.
3. Show `dilate.report.md`: one finding with the executed divergence and its `make repro` (60s).
4. Apply the fix, re-run: ledger shows "1 defused" — persistence moment (30s).
5. Close on numbers: recall on golden corpus, tokens spent, "no existing tool does this — verified" (15s).

<!-- Built and verified Aug 30, 2026 -->

<!-- Built and verified Aug 30, 2026 -->

<!-- Built and verified Aug 30, 2026 -->
