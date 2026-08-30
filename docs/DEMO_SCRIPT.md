# Dilate 3-Minute Live Demo Script ⏳

## 1. Opening Hook (30s)
*"Every nontrivial codebase has logic whose correctness depends on when it runs — and almost nothing tests it, because humans can't wait for February 29 or March 1st. In 2026, Mozilla Servo's CI broke because of a hardcoded 10-year expiry date. Dilate is the autonomous QA engineer that time-travels inside your repository to prove these bugs before they detonate."*

## 2. Live Scan & Seam Mapping (45s)
- Run `python -m dilate_scan fixtures/py-billing`
- Show Scout extracting clock seams across ASTs in milliseconds into `artifacts/seams.json`.

## 3. Virtual Clock Warp & Execution Proof (60s)
- Run `python scripts/run_pipeline.py` (or `python -m dilate_pipe`)
- Show baseline run at $T_0$ passing cleanly, then virtual clock warping to $T'$ across expiration boundary.
- Reducer minimizes the difference and records behavioral divergence in `reports/dilate.report.md`.

## 4. Human Approval Gate & Persistence (30s)
- Show Scribe requesting human approval before any external PR is opened.
- Re-run on fixed codebase: Temporal ledger reports *"1 bomb defused, 0 regressed"*.

## 5. Close & Evaluation Numbers (15s)
- MSR-151 Golden Corpus benchmark: **100% recall** on seeded classes, **zero false headlines**.
- Total pipeline cost: **$0.0285 / 16,200 tokens**.
