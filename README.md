<h1 align=center> Dilate </h1>

> **The autonomous QA engineer who tests your code in the future.**

Dilate maps every place your code touches the clock, then **travels through time** inside a sandboxed replica of your repository. By warping virtual clocks across Daylight Saving Time (DST) transitions, leap days, month ends, timezone boundaries, and hardcoded expiration dates, Dilate proactively catches the temporal bugs that pass CI today and detonate months or years later.

Every finding ships with **executed differential proof** ($T_0$ vs $T'$), zero static noise, and a mandatory **human approval gate** before anything leaves the machine.

---

## 📑 Table of Contents

- [The Core Problem](#-the-core-problem)
- [How Dilate Works](#-how-dilate-works)
- [The Five Canonical Bug Classes](#-the-five-canonical-bug-classes)
- [System Architecture](#-system-architecture)
- [The Three Inviolable Tenets](#-the-three-inviolable-tenets)
- [Control Room GUI (`dilate-console`)](#-control-room-gui-dilate-console)
- [FastMCP Virtual Clock Protocol](#-fastmcp-virtual-clock-protocol)
- [Benchmark & Evaluation](#-benchmark--evaluation)
- [Quickstart & Installation](#-quickstart--installation)
- [CLI Reference](#-cli-reference)
- [Repository Structure](#-repository-structure)
- [Documentation & Links](#-documentation--links)

---

## 🎯 The Core Problem

Every nontrivial codebase contains logic whose correctness depends on *when* it runs - yet almost nothing in modern CI pipelines tests future time:
- **Real-world outages:** In 2026, Mozilla Servo's CI failed because a decade-old test contained a hardcoded 2026 expiration date.
- **Empirical validation:** The MSR 2025 study (*"It's About Time"*, Padhye et al.) analyzed 151 real-world date/time bugs in open-source projects, concluding that automated temporal bug detection was critical yet unbuilt future work.
- **Passive tooling gaps:** Tools like `freezegun` or `libfaketime` can freeze clocks, but only when a human manually aims them. CodeQL heuristics suffer from high false-positive rates, and generic fuzzers do not understand calendar boundaries.

**Dilate closes this gap by autonomously aiming the frozen clock.**

---

## ⚙️ How Dilate Works

Dilate combines multi-agent orchestration with sandboxed OS and runtime-level time virtualization:

```
                      ┌──────────────────────────────────────┐
                      │           TrueForge Server           │
                      │  (subagent context & approval gates) │
                      └───────┬──────────────┬───────────────┘
                              │              │
        artifacts/seams.json  │              │  manifest.yaml
   ┌──────────┐         ┌─────▼────────┐     │     ┌──────────────┐
   │  SCOUT   ├────────►│ CARTOGRAPHER ├─────┴────►│ HARNESS BLDR │
   │(Tree-sit)│         │(Hypotheses)  │           │ (Sandboxes)  │
   └──────────┘         └──────────────┘           └──────┬───────┘
                                                          │
                                     missions/M-*/runs/*.json
                               ┌──────────────────────────▼───────┐
                               │             WARPER               │
                               │  (Dual-run: baseline T₀ vs T')   │
                               └──────────────┬───────────────────┘
                                              │ diffs
                               ┌──────────────▼───────────────────┐
                               │             REDUCER              │
                               │  (Executable proof synthesis)    │
                               └──────────────┬───────────────────┘
                                              │ findings/F-*.json
    ┌─────────────────────────────────────────▼───────────────────────────┐
    │                 TEMPORAL LEDGER (SQLite Database)                   │
    └─────────────────────────────────────────┬───────────────────────────┘
                                              │
                               ┌──────────────▼───────────────────┐
                               │          APPROVAL GATE           │
                               │ (Human sign-off on PRs/actions)  │
                               └──────────────┬───────────────────┘
                                              │
                               ┌──────────────▼───────────────────┐
                               │             SCRIBE               │
                               │  (Markdown reports & repro Make) │
                               └──────────────────────────────────┘
```

1. **Scout (Seam Extraction):** High-speed AST scanning with `tree-sitter` (Python & JavaScript) locates every clock access point (timestamps, comparisons, scheduled jobs, intervals).
2. **Cartographer (Hypothesis Generation):** Synthesizes boundary-condition hypotheses around critical calendar instants (leap seconds, leap days, DST folds, hardcoded limits).
3. **Harness Builder (Mission Setup):** Constructs isolated, self-contained test harnesses and execution manifests for each hypothesis.
4. **Warper (Virtual Time Manipulation):** Executes the target code inside isolated sandboxes at baseline time $T_0$ and warped time $T'$ using dual-layer time manipulation (`libfaketime` + language shims).
5. **Reducer (Proof Synthesis):** Compares observable states between $T_0$ and $T'$. If and only if observable behavior diverges, it synthesizes a minimal reproduction command and evidence record.
6. **Temporal Ledger & Approval Gate:** Stores findings in a persistent SQLite ledger to track state transitions (new, defused, regressed). Destructive external actions (e.g., opening a GitHub PR) require explicit human approval.

---

## 🧩 The Five Canonical Bug Classes

Dilate is calibrated to detect five primary classes of temporal bugs:

| # | Bug Class | Root Cause | Real-World Failure Scenario |
|---|---|---|---|
| 1 | `expiry` | Hardcoded date literals or static validity windows | Feature flags, trial periods, or certificates that silently disable features once the calendar advances. |
| 2 | `dst_arith` | Naive 24-hour additions across DST boundaries | Daily schedulers advancing by `86400s` / `24h` landing on duplicate or skipped hours during spring-forward/fall-back. |
| 3 | `tz_naive` | Mixing naive and aware datetimes, raw ISO slicing | String-slicing ISO timestamps ignoring UTC offsets, causing night-batch jobs to process wrong transaction days. |
| 4 | `calendar_math` | Unclamped month/day arithmetic | Calling `.replace(day=31)` on months with fewer days (e.g., February 30th exception crashes). |
| 5 | `sched_drift` | UTC vs local timezone mismatches in cron schedules | Nightly maintenance jobs running during peak business hours in target client timezones. |

---

## 🏛️ System Architecture

Dilate is organized into distinct, modular subsystems:

### 1. Clock Engine (`mcp/dilate-clock`)
A custom **FastMCP** server providing virtual clock tools with dual-layer time manipulation:
- **OS Layer:** `libfaketime` (`LD_PRELOAD`) intercepting `clock_gettime`, `gettimeofday`, and system clock syscalls.
- **Runtime Layer:** Language-level shims (`sitecustomize.py` for Python and `--require` for Node.js) patching standard library date/time modules (`datetime`, `Date.now()`).

### 2. Scout Scanner (`scanner/`)
A fast tree-sitter AST parser extracting syntactic and semantic clock seams from source code repositories into `artifacts/seams.json`.

### 3. Pipeline & Ledger (`pipeline/`)
The core state machine implementing Cartographer, Harness Builder, Warper, Reducer, Scribe, and the SQLite **Temporal Ledger** (`ledger/dilate.sqlite3`).

### 4. Control Room GUI (`console/`)
A zero-dependency, local web GUI providing real-time visibility into runs, seams, evidence diffs, cost breakdowns, and the human approval queue.

---

## 🛡️ The Three Inviolable Tenets

1. **No Finding Without Executed Proof:** Static suspicion alone remains a low-confidence ledger record. Headlines and reports require a successful baseline run at $T_0$ and a warped run at $T'$ demonstrating divergence.
2. **Deterministic Time-Travel (No Masquerading):** Any mission where virtual time falls back to system wall clock is immediately flagged as `INVALID_CLOCK`.
3. **Strict Human-in-the-Loop Gate:** Writing local markdown reports is auto-approved; publishing PRs, posting issue comments, or notifying stakeholders requires recorded approval from a named human.

---

## 🎛️ Control Room GUI (`dilate-console`)

The Dilate Control Room is a production-grade, zero-dependency local web console.

```bash
# Launch the web interface (default: http://127.0.0.1:8618)
dilate-console
```

### Key Surfaces
- **Overview Dashboard:** Latest run metrics, active findings categorized by severity, MSR-151 eval scores, and pending approval alerts.
- **Finding Inspector:** Deep-linkable finding views (`#/finding/F-0001`) featuring side-by-side $T_0$ vs $T'$ state diffs, Rule-2 clock validation tables, and one-click Docker reproduction commands.
- **Seam Map:** Searchable and filterable visualization of `artifacts/seams.json` by file, line number, language, and bug classification.
- **Cost Analytics:** Token utilization and USD breakdown derived directly from temporal ledger metrics.
- **Approval Gate Queue:** Interactive queue for approving or rejecting external actions with recorded human attribution and an immutable audit trail.

### Security & Hardening Posture
- **Loopback Enforcement:** Binds exclusively to `127.0.0.1` by default (requires `--allow-remote` for external hosts).
- **Strict Content Security Policy (CSP):** Per-request nonce CSP (`default-src 'none'`) with zero inline scripts.
- **Bounded Payloads & Resilient Client:** Request limits capped at 64 KiB, automatic 8s request timeouts, and non-blocking background polling.

---

## 🔌 FastMCP Virtual Clock Protocol

The `dilate-clock` FastMCP server exposes a standard tool interface for agents and harnesses:

```json
{
  "tools": [
    {
      "name": "clock_warp",
      "description": "Warps virtual clock to an absolute ISO-8601 instant or relative offset.",
      "parameters": { "target": "2027-03-01T00:00:00Z", "freeze": true }
    },
    {
      "name": "clock_step",
      "description": "Steps the virtual clock forward by a specified delta (e.g., '10m', '2h', '1d')."
    },
    {
      "name": "clock_set_tz",
      "description": "Configures POSIX or IANA timezone inside the running sandbox."
    },
    {
      "name": "exec_cmd",
      "description": "Executes target command under the active virtual time and timezone context."
    },
    {
      "name": "snapshot_take",
      "description": "Captures observable filesystem and database state for differential reduction."
    }
  ]
}
```

---

## 📈 Benchmark & Evaluation

Dilate was evaluated against the **MSR 2025 date/time benchmark dataset** (*"It's About Time"*):

| Metric | Result | Target / Standard |
|---|---|---|
| **Detection Recall** | **100%** (10/10 target bombs caught) | $\ge 80\%$ baseline |
| **False Headlines** | **0** (Zero false positives reported) | 0 acceptable |
| **Differential Evidence Rate** | **100%** backed by dual-run state diffs | 100% required |
| **End-to-End Execution Cost** | **$0.0285 / 16,200 tokens** per pipeline run | Budget-efficient |
| **Test Suite Coverage** | **256 passed** across all packages | 100% green |

---

## 🚀 Quickstart & Installation

### Prerequisites
- Python 3.11 or higher
- `uv` (recommended) or `pip`
- Docker (for full sandbox isolation) or `libfaketime` (for local Linux execution)

### 1. Clone & Set Up Environment

```bash
git clone https://github.com/devanshindepth/dilate.git
cd dilate

# Create and activate virtual environment
uv venv
source .venv/Scripts/activate  # On Windows (PowerShell): .venv\Scripts\Activate.ps1
```

### 2. Install Packages

```bash
# Install scanner, pipeline, MCP server, and web console in editable mode
uv pip install -e scanner -e pipeline -e mcp/dilate-clock -e console pytest
```

### 3. Run the Test Suite

```bash
python -m pytest scanner/tests pipeline/tests mcp/dilate-clock/tests console/tests -v
```

---

## 💻 CLI Reference

### 1. Scan a Codebase for Clock Seams
```bash
# Run Scout AST analysis on a target directory
dilate-scan ./path-to-project --output artifacts/seams.json
```

### 2. Execute Time-Travel Pipeline
```bash
# Run the end-to-end pipeline across extracted seams
python scripts/run_pipeline.py

# or via Python module:
python -m dilate_pipe
```

### 3. Start the Control Room GUI
```bash
# Start the web dashboard on port 8618
dilate-console

# Additional options:
dilate-console --port 9000 --no-browser --access-log
```

---

## 📁 Repository Structure

```
dilate/
├── artifacts/             # Pipeline intermediate artifacts (seams.json, hypotheses.jsonl)
├── console/               # Control Room Web GUI (FastAPI-free, zero-dep native server)
│   ├── src/dilate_console/
│   │   ├── static/        # Nonce-secured CSP single-page interface
│   │   ├── data.py        # Data access layer for ledger & findings
│   │   └── server.py      # Hardened HTTP server & JSON API
│   └── tests/             # Security, API, and UI contract tests
├── docs/                  # Architectural specs, demo scripts, and design plans
│   ├── ARCHITECTURE.md    # System architecture and dataflow
│   ├── DEMO_SCRIPT.md     # 3-minute live presentation guide
│   └── PLAN.md            # Detailed roadmap and implementation plan
├── eval/                  # Golden corpus and MSR-151 evaluation benchmarks
├── findings/              # Executed differential evidence records (F-*.json)
├── fixtures/              # Test fixtures across all 5 bug classes (Python & JavaScript)
├── ledger/                # Persistent SQLite database (runs, missions, approvals)
├── mcp/dilate-clock/      # FastMCP virtual clock server & dual-layer shims
├── pipeline/              # Subagent pipeline stages (Scout, Cartographer, Warper, Reducer)
├── scanner/               # Tree-sitter AST clock-seam extractor
└── scripts/               # Pipeline execution, evaluation, and demo runners
```

---

## 📚 Documentation & Links

- 🏛️ [System Architecture](docs/ARCHITECTURE.md)
- 📋 [Implementation Plan](docs/PLAN.md)
- 🎬 [3-Minute Demo Walkthrough](https://youtu.be/Uk-z9MFkO6E)
- 📝 [Changelog](CHANGELOG.md)
- 📜 [Apache-2.0 License](LICENCE.md)

---

<div align="center">
  <sub>Built with precision for temporal resilience. Dilate eliminates time bombs before they reach production.</sub>
</div>

