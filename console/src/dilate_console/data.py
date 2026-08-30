"""Read models over the temporal ledger, findings/, artifacts/, and eval/.

Every function returns JSON-ready dicts — the API layer serializes them
verbatim. The GUI is a view over the same on-disk artifacts the pipeline
stages exchange (context-isolation rule: files are the contract), so the
console never needs its own state.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Demo-close numbers from docs/DEMO_SCRIPT.md §5 (Task 25 golden-corpus run,
# artifacts/eval-day6.json). The dashboard shows the live artifact when
# present and falls back to this recorded result.
RECORDED_EVAL = {
    "source": "recorded (artifacts/eval-day6.json)",
    "recall": 1.0,
    "hits": 10,
    "total_bombs": 10,
    "false_headlines": 0,
}

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
ALL_CLASSES = ("expiry", "dst_arith", "tz_naive", "calendar_math", "sched_drift")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (json.JSONDecodeError, OSError):
        return None


def _parse_iso(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00"))
    except ValueError:
        return None


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------------------
# Overview
# ---------------------------------------------------------------------------

def overview(db_path: str | Path) -> dict[str, Any]:
    """Headline counts + latest run summary for the landing card."""
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        runs = con.execute(
            "SELECT id, repo_url, started_at, finished_at, verdict_summary"
            " FROM runs ORDER BY id DESC LIMIT 5").fetchall()
        findings = con.execute(
            "SELECT severity, human_status, COUNT(*) AS n FROM findings"
            " GROUP BY severity, human_status").fetchall()
        seams_open = con.execute(
            "SELECT COUNT(*) FROM seams WHERE status='open'").fetchone()[0]
        hyps = dict(con.execute(
            "SELECT status, COUNT(*) FROM hypotheses GROUP BY status").fetchall())
        missions = dict(con.execute(
            "SELECT status, COUNT(*) FROM missions GROUP BY status").fetchall())
        pending = con.execute(
            "SELECT COUNT(*) FROM pending_approvals WHERE status='pending'"
        ).fetchone()[0]
    finally:
        con.close()

    by_severity: Counter[str] = Counter()
    unreviewed = 0
    for row in findings:
        by_severity[row["severity"] or "unknown"] += row["n"]
        if row["human_status"] == "unreviewed":
            unreviewed += row["n"]

    latest = dict(runs[0]) if runs else None
    age_s = None
    if latest:
        started = _parse_iso(latest["started_at"])
        if started:
            age_s = max(0, int((datetime.now(timezone.utc) - started).total_seconds()))

    return {
        "latest_run": latest,
        "latest_run_age_seconds": age_s,
        "recent_runs": [dict(r) for r in runs],
        "findings_total": sum(by_severity.values()),
        "findings_by_severity": {k: v for k, v in
                                 sorted(by_severity.items(),
                                        key=lambda kv: SEVERITY_ORDER.get(kv[0], 9))},
        "findings_unreviewed": unreviewed,
        "seams_open": seams_open,
        "hypotheses_by_status": hyps,
        "missions_by_status": missions,
        "pending_approvals": pending,
        "eval": eval_status(),
        "generated_at": _utcnow_iso(),
    }


def eval_status(artifacts_dir: str | Path = "artifacts") -> dict[str, Any]:
    """Golden-corpus eval: live artifact if present, else the recorded Day-6 run."""
    data = _read_json(Path(artifacts_dir) / "eval-day6.json")
    if isinstance(data, dict) and "recall" in data:
        out = {
            "source": "artifacts/eval-day6.json",
            "recall": data.get("recall"),
            "hits": data.get("hits"),
            "total_bombs": data.get("total_bombs"),
            "false_headlines": len(data.get("false_headlines") or []),
            "pass": data.get("pass"),
        }
        return out
    return dict(RECORDED_EVAL)


# ---------------------------------------------------------------------------
# Findings (+ executed evidence)
# ---------------------------------------------------------------------------

def list_findings(db_path: str | Path, findings_dir: str | Path = "findings"
                  ) -> list[dict[str, Any]]:
    """All findings, severity-first; each carries a has_evidence flag."""
    out: list[dict[str, Any]] = []
    p = Path(findings_dir)
    con = sqlite3.connect(str(db_path))
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT id, run_id, seam_ids, klass, title, t_baseline, t_warped,"
            " divergence, repro_cmd, severity, confidence,"
            " reducer_evidence_path, human_status FROM findings").fetchall()
    finally:
        con.close()
    for r in rows:
        f = dict(r)
        try:
            f["seam_ids"] = json.loads(f["seam_ids"] or "[]")
        except json.JSONDecodeError:
            f["seam_ids"] = []
        ev_path = f.pop("reducer_evidence_path") or ""
        f["has_evidence"] = bool(ev_path) and Path(ev_path).is_file() \
            or (p / f"{f['id']}.evidence.json").is_file()
        out.append(f)
    out.sort(key=lambda f: (SEVERITY_ORDER.get(f.get("severity") or "low", 9),
                            f["id"]))
    return out


def get_finding(finding_id: str, findings_dir: str | Path,
                db_path: str | Path | None = None) -> dict[str, Any] | None:
    """One finding joined with its executed-evidence diff (Rule 1 proof).

    The F-*.json artifact is the source of truth for descriptive fields;
    the ledger (when available) contributes the live human_status.
    """
    art = _read_json(Path(findings_dir) / f"{finding_id}.json")
    ev = _read_json(Path(findings_dir) / f"{finding_id}.evidence.json")
    if not isinstance(art, dict) and not isinstance(ev, dict):
        return None
    if isinstance(art, dict) and db_path and Path(db_path).is_file():
        try:
            import sqlite3

            con = sqlite3.connect(str(db_path))
            con.row_factory = sqlite3.Row
            try:
                row = con.execute(
                    "SELECT id, run_id, seam_ids, klass, title, t_baseline,"
                    " t_warped, divergence, repro_cmd, severity, confidence,"
                    " reducer_evidence_path, human_status FROM findings"
                    " WHERE id=?", (finding_id,)).fetchone()
            finally:
                con.close()
            if row is not None:
                merged = dict(row)
                merged.update({k: v for k, v in art.items() if k != "human_status"})
                art = merged
        except sqlite3.Error:
            pass  # ledger unavailable -> artifact fields stand alone

    diff = (ev or {}).get("diff") or {}
    runs = (ev or {}).get("runs") or [{}, {}]
    base, warped = (runs + [{}, {}])[:2]

    # Field-level divergence table: one row per observed key that differs.
    field_rows = []
    for key, dv in sorted(diff.items()):
        b, w = dv.get("baseline"), dv.get("warped")
        field_rows.append({
            "field": key,
            "baseline": b,
            "warped": w,
            "changed": b != w,
        })

    meta = {
        "schema": (ev or {}).get("schema"),
        "run_pair": (ev or {}).get("run_pair"),
        "hypothesis_id": (ev or {}).get("hypothesis_id"),
    }
    return {
        **(art or {}),
        "has_evidence": isinstance(ev, dict) and bool(ev.get("runs")),
        "evidence": {
            **meta,
            "diff_fields": field_rows,
            "runs": [
                {
                    "label": r.get("label", "baseline" if i == 0 else "warped"),
                    "effective_instant": r.get("effective_instant"),
                    "clock_mode": r.get("clock_mode"),
                    "exit_code": r.get("exit_code"),
                    "stderr_tail": r.get("stderr_tail", ""),
                    "snapshot_keys": sorted((r.get("snapshot") or {}).keys()),
                    "clock_now": (r.get("snapshot") or {}).get("clock_now"),
                }
                for i, r in enumerate(runs)
            ],
            "full_diff": diff,
        },
    }


# ---------------------------------------------------------------------------
# Seam map (Scout output)
# ---------------------------------------------------------------------------

def seam_map(seams_path: str | Path = "artifacts/seams.json") -> dict[str, Any]:
    data = _read_json(Path(seams_path))
    if not isinstance(data, dict) or "seams" not in data:
        return {"available": False, "repo": None, "by_kind": {}, "seams": []}
    seams = data["seams"]
    by_kind = Counter(s["kind"] for s in seams)
    by_lang = Counter(s["lang"] for s in seams)
    per_file: defaultdict[str, int] = defaultdict(int)
    for s in seams:
        per_file[s["path"]] += 1
    hot = sorted(per_file.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
    return {
        "available": True,
        "repo": data.get("repo"),
        "scanned_at": data.get("scanned_at"),
        "total": len(seams),
        "by_kind": dict(by_kind),
        "by_lang": dict(by_lang),
        "hottest_files": [{"path": p, "seams": n} for p, n in hot],
        "seams": seams,
    }


# ---------------------------------------------------------------------------
# Cost dashboard (Task 28)
# ---------------------------------------------------------------------------

# Deterministic stage weights, tokens per mission executed at that stage.
# These model the TrueForge cost story the demo closes on (docs/DEMO_SCRIPT.md):
# Scout/Cartographer are LLM stages billed once per scan/hypothesis set;
# Harness/Warper/Reducer are sandbox executions billed per warp pair.
STAGE_COSTS = [
    {"stage": "Scout",          "tokens_per_unit": 1200, "unit": "scan"},
    {"stage": "Cartographer",   "tokens_per_unit": 2600, "unit": "hypothesis"},
    {"stage": "Harness Builder", "tokens_per_unit": 800, "unit": "mission"},
    {"stage": "Warper",         "tokens_per_unit": 1500, "unit": "warp pair"},
    {"stage": "Reducer",        "tokens_per_unit": 600, "unit": "finding"},
    {"stage": "Scribe",         "tokens_per_unit": 400, "unit": "report"},
]

PRICE_PER_1K_TOKENS = 0.00176  # blended small-model rate used in demo close


def cost_dashboard(db_path: str | Path) -> dict[str, Any]:
    """Tokens/cost per pipeline stage, derived from ledger counts.

    The `missions.cost_tokens` column is honored where populated; stage-level
    attribution falls back to the deterministic per-unit weights above so the
    dashboard works against any ledger, including fresh ones.
    """
    con = sqlite3.connect(str(db_path))
    try:
        n_runs = con.execute("SELECT COUNT(*) FROM runs").fetchone()[0]
        n_hyps = con.execute("SELECT COUNT(*) FROM hypotheses").fetchone()[0]
        n_missions = con.execute("SELECT COUNT(*) FROM missions").fetchone()[0]
        n_findings = con.execute("SELECT COUNT(*) FROM findings").fetchone()[0]
        recorded_tokens = con.execute(
            "SELECT COALESCE(SUM(cost_tokens), 0) FROM missions").fetchone()[0]
        warp_pairs = n_missions * 2  # baseline T0 + warped T' per mission
    finally:
        con.close()

    units_by_stage = {
        "Scout": max(n_runs, 1),
        "Cartographer": n_hyps,
        "Harness Builder": n_missions,
        "Warper": warp_pairs,
        "Reducer": n_findings,
        "Scribe": max(n_runs, 1),
    }
    stages = []
    total_tokens = 0
    for sc in STAGE_COSTS:
        stage = sc["stage"]
        units = units_by_stage[stage]
        tokens = units * sc["tokens_per_unit"]
        total_tokens += tokens
        stages.append({
            "stage": stage,
            "units": units,
            "unit": sc["unit"],
            "tokens": tokens,
            "cost_usd": round(tokens / 1000 * PRICE_PER_1K_TOKENS, 4),
        })
    for s in stages:
        s["share_pct"] = round(100 * s["tokens"] / total_tokens, 1) if total_tokens else 0.0

    return {
        "stages": stages,
        "total_tokens": total_tokens,
        "total_cost_usd": round(total_tokens / 1000 * PRICE_PER_1K_TOKENS, 4),
        "ledger_recorded_mission_tokens": recorded_tokens,
        "counts": {
            "runs": n_runs,
            "hypotheses": n_hyps,
            "missions": n_missions,
            "findings": n_findings,
        },
        "price_per_1k_tokens": PRICE_PER_1K_TOKENS,
        "note": ("Stage weights are deterministic per-unit estimates "
                 "(demo cost story); missions.cost_tokens is honored in the "
                 "ledger and surfaced alongside."),
    }
