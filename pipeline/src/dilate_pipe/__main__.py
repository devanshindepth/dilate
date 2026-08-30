"""`dilate-pipe` / `python -m dilate_pipe` — CLI runner for the Dilate temporal pipeline.

Runs the full end-to-end temporal verification cycle:
Scout (AST Scan) -> Cartographer (Hypotheses) -> Warper (Docker Virtual Time) -> Reducer -> Scribe (Report).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import orchestrator, scribe

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _default_repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "fixtures").is_dir() or (candidate / "ledger").is_dir():
            return candidate
    return Path.cwd()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dilate-pipe",
        description="Dilate — autonomous time-travel QA pipeline over calendar boundaries.",
    )
    parser.add_argument(
        "--repo",
        default=None,
        type=Path,
        help="Path to target repository to test (default: workspace root)",
    )
    parser.add_argument(
        "--scan",
        action="store_true",
        help="Run Scout AST scanner before executing hypotheses",
    )
    parser.add_argument(
        "--hyps",
        default=None,
        type=Path,
        help="Path to hypotheses.jsonl (default: artifacts/hypotheses.jsonl)",
    )
    parser.add_argument(
        "--db",
        default=None,
        type=Path,
        help="SQLite ledger path (default: ledger/dilate.sqlite3)",
    )
    parser.add_argument(
        "--report",
        default=None,
        type=Path,
        help="Path to write markdown report (default: reports/dilate.report.md)",
    )
    parser.add_argument(
        "--clean-state",
        action="store_true",
        help="Clear prior session run-state before executing",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output raw JSON summary",
    )
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Suppress stage-by-stage progress logs",
    )

    args = parser.parse_args(argv)
    root = (args.repo.resolve() if args.repo else _default_repo_root())

    artifacts_dir = root / "artifacts"
    missions_dir = root / "missions"
    findings_dir = root / "findings"
    reports_dir = root / "reports"
    ledger_path = args.db.resolve() if args.db else root / "ledger" / "dilate.sqlite3"
    hyps_path = args.hyps.resolve() if args.hyps else artifacts_dir / "hypotheses.jsonl"
    seams_path = artifacts_dir / "seams.json"
    state_path = artifacts_dir / "run-state.json"
    report_path = args.report.resolve() if args.report else reports_dir / "dilate.report.md"

    # Ensure directories exist
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    missions_dir.mkdir(parents=True, exist_ok=True)
    findings_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    ledger_path.parent.mkdir(parents=True, exist_ok=True)

    if args.clean_state and state_path.exists():
        state_path.unlink()

    # Step 1: Scout AST Scan if requested or if seams.json is missing
    if args.scan or not seams_path.exists():
        if not args.quiet:
            print("⏳ [1/4] Scout: Scanning AST for clock seams...")
        target_scan = root / "fixtures" if (root / "fixtures").is_dir() else root
        scan_proc = subprocess.run(
            [sys.executable, "-m", "dilate_scan", str(target_scan),
             "--json", str(seams_path), "--quiet"],
            cwd=root,
            capture_output=True,
            text=True,
        )
        if scan_proc.returncode != 0:
            print(f"error: Scout AST scan failed: {scan_proc.stderr.strip()}", file=sys.stderr)
            return 1

    if not hyps_path.exists():
        print(f"error: hypotheses file not found: {hyps_path}", file=sys.stderr)
        return 1

    # Step 2: Orchestrated Warp & Differential Execution
    if not args.quiet:
        print("⏳ [2/4] Warper: Executing baseline vs virtual clock warp pairs in sandbox...")

    progress_fn = (lambda msg: None) if args.quiet else (lambda msg: print(f"    {msg}"))

    try:
        summary = orchestrator.run_pipeline(
            hyps_path=hyps_path,
            seams_path=seams_path,
            missions_dir=missions_dir,
            findings_dir=findings_dir,
            db_path=ledger_path,
            state_path=state_path,
            repo_root=root,
            progress=progress_fn,
        )
    except Exception as e:
        print(f"error during pipeline execution: {e}", file=sys.stderr)
        return 1

    # Step 3: Scribe Report Generation
    if not args.quiet:
        print("⏳ [3/4] Scribe: Generating differential report...")
    scribe.write_report(
        out_path=report_path,
        findings_dir=findings_dir,
        db_path=ledger_path,
        current_run_id=summary.get("run_id"),
        title=f"Dilate Temporal Report — {root.name}",
    )

    # Step 4: Summary Output
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print("⏳ [4/4] Pipeline Complete ✅")
        print("=" * 60)
        print(f"  Run ID:            {summary.get('run_id')}")
        print(f"  Confirmed Bombs:   {summary.get('findings')} finding(s)")
        print(f"  Refuted / Safe:    {summary.get('refuted')} hypothesis(es)")
        print(f"  Invalid Clocks:    {summary.get('invalid_clocks')}")
        print(f"  Bug Classes:       {', '.join(summary.get('classes_confirmed', [])) or 'None'}")
        print(f"  Markdown Report:   {report_path}")
        print(f"  Temporal Ledger:   {ledger_path}")
        print("=" * 60)

    return 0


if __name__ == "__main__":
    sys.exit(main())
