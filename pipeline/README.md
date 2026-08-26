# dilate-pipe

Pipeline stages for Dilate (Day 3+): temporal ledger persistence, Harness
Builder v0 (mission manifests + driver exec), Warper core (baseline T0 vs
warped T′ differential runs), and Reducer v0 (findings packaging).

Stages pass artifacts via files (`artifacts/hypotheses.jsonl`,
`missions/M-*/…`, `findings/F-*.json`) — never through prompts — per the
context-isolation rule in `CONTEXT.md`.

Layout:

- `src/dilate_pipe/ledger.py` — SQLite persistence over `ledger/schema.sql`
- `src/dilate_pipe/harness.py` — mission manifest build/validate/exec
- `src/dilate_pipe/warper.py`  — clock-validity checks, snapshot diffs, run pairs
- `src/dilate_pipe/reducer.py` — divergence → `F-*.json` finding packages

Tests: `.venv/Scripts/python.exe -m pytest pipeline/tests -q` from repo root.
The Warper/Harness live-run tests are skipped unless docker is reachable.
