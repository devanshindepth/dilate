# dilate-scan

**Scout** — the mechanical seam-extraction stage of Dilate. Walks a target
repository, parses Python and JavaScript with tree-sitter, and emits every
*clock seam* (a place where code behavior depends on the wall clock) to
`artifacts/seams.json`.

Purely mechanical: no LLM judgment about risk here — that is Cartographer's
job. Static-only seams are low-confidence ledger rows (`status='open'`);
headlines still require executed divergence per Dilate hard rule 1.

## Usage

```bash
python -m dilate_scan <repo-path>            # human summary
python -m dilate_scan <repo> --json out.json # emit seams.json artifact
python -m dilate_scan <repo> --lang py,js
```

## Seam kinds

`tz_naive` · `expiry` · `dst_arith` · `calendar_math` · `sched_drift`
