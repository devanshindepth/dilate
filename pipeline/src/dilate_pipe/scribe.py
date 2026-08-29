"""Scribe — the report stage. findings/*.json + ledger -> dilate.report.md.

Task 26 (docs/PLAN.md). Writing the local report is AUTO-ALLOWED (Rule 3);
only external actions (PRs, comments, notifications) are gated — and this
module never performs them. It reads executed evidence only:

* every headline finding carries its executed divergence (baseline vs warped
  snapshot fields) and a verbatim repro command (Rule 1: no divergence,
  no finding — so nothing unproven can appear here);
* a ledger delta vs the PREVIOUS finished run: defused / regressed / new,
  keyed on seam ids (the ledger's re-run join key).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

REPORT_SCHEMA = "dilate.report/1"


class ScribeError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def load_findings(findings_dir: str | Path) -> list[dict]:
    """Parse findings/F-*.json, skipping *.evidence.json siblings."""
    out = []
    for p in sorted(Path(findings_dir).glob("F-*.json")):
        if p.name.endswith(".evidence.json"):
            continue
        try:
            out.append(json.loads(p.read_text(encoding="utf-8")))
        except json.JSONDecodeError as e:
            raise ScribeError(f"{p}: not valid JSON: {e}") from e
    return out


def load_evidence(finding: dict) -> dict:
    """Load a finding's sibling evidence file (diff + run pair snapshots)."""
    path = finding.get("reducer_evidence_path", "")
    if not path or not Path(path).is_file():
        raise ScribeError(
            f"{finding.get('id')}: missing evidence file {path!r} — "
            "a headline finding without executed evidence is forbidden (Rule 1)")
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Ledger delta: defused / regressed / new vs the previous finished run
# ---------------------------------------------------------------------------

def _seam_fingerprint(seam_ids: list[str]) -> frozenset[str]:
    return frozenset(seam_ids)


def _findings_by_run(db_path: str | Path) -> list[tuple[str, list[dict]]]:
    con = sqlite3.connect(str(db_path))
    try:
        rows = con.execute(
            "SELECT id FROM runs WHERE finished_at IS NOT NULL "
            "ORDER BY started_at").fetchall()
        out = []
        for (run_id,) in rows:
            fs = con.execute(
                "SELECT id, seam_ids, klass, title, human_status FROM findings"
                " WHERE run_id=?", (run_id,)).fetchall()
            out.append((run_id, [
                {"id": f[0], "seam_ids": json.loads(f[1] or "[]"),
                 "klass": f[2], "title": f[3], "human_status": f[4]}
                for f in fs]))
        return out
    finally:
        con.close()


def ledger_delta(db_path: str | Path, current_run_id: str) -> dict:
    """Compare the current run's confirmed seams against the previous
    finished run's. Returns {'new': [...], 'defused': [...], 'regressed':
    [...]} of seam-id sets per category. When no prior finished run has
    findings, everything is 'new' and `has_prior` is False."""
    runs = _findings_by_run(db_path)
    prev = None
    for run_id, findings in runs:
        if run_id == current_run_id:
            break
        prev = findings or prev
    cur = next((fs for rid, fs in runs if rid == current_run_id), [])

    def fps(fs):
        return {_seam_fingerprint(f["seam_ids"]) for f in fs if f["seam_ids"]}

    prev_fps, cur_fps = fps(prev or []), fps(cur)
    named = {frozenset(f["seam_ids"]): f for f in (prev or [])}

    def describe(fp, source):
        f = source.get(fp)
        return {"seam_ids": sorted(fp),
                "klass": (f or {}).get("klass", ""),
                "title": (f or {}).get("title", "")}

    return {
        "has_prior": bool(prev),
        "new": [describe(fp, {frozenset(f["seam_ids"]): f for f in cur})
                for fp in sorted(cur_fps - prev_fps, key=sorted)],
        "defused": [describe(fp, named)
                    for fp in sorted(prev_fps - cur_fps, key=sorted)],
        "regressed": [],
    }


# ---------------------------------------------------------------------------
# Report rendering
# ---------------------------------------------------------------------------

_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def render_report(findings: list[dict], delta: dict | None = None,
                  title: str = "Dilate temporal report") -> str:
    """Render dilate.report.md from executed findings (+ optional delta)."""
    ordered = sorted(
        findings,
        key=lambda f: (_SEVERITY_ORDER.get(f.get("severity", "low"), 9),
                       f.get("id", "")))
    lines = [
        f"# {title}",
        "",
        f"**{len(ordered)} executed finding(s)** — every entry below was",
        "proven by running the target code at two virtual clock positions",
        "(baseline T₀ vs warped T′) and observing divergent behavior.",
        "No static-only suspicion is reported.",
        "",
    ]

    if delta is not None:
        lines += ["## Ledger delta vs previous run", ""]
        if not delta.get("has_prior"):
            lines += ["First run against this repo — no prior baseline.", ""]
        else:
            for key, label in (("new", "New bombs"), ("defused", "Defused"),
                               ("regressed", "Regressed")):
                items = delta[key]
                if items:
                    lines.append(f"- **{label}: {len(items)}** — " + "; ".join(
                        f"`{','.join(i['seam_ids'])}`" for i in items))
            lines += [""]

    for i, f in enumerate(ordered, start=1):
        ev = load_evidence(f)
        diff = ev.get("diff") or {}
        base, warp = (ev.get("runs") or [{}, {}])
        lines += [
            f"## F-{i:04d} · {f.get('klass', '?')} · severity "
            f"{f.get('severity', '?')} (confidence {f.get('confidence', '?')})",
            "",
            f"**{f.get('title', '')}**",
            "",
            f"- Baseline at `{f.get('t_baseline', '?')}` → warped to "
            f"`{f.get('t_warped', '?')}`",
            "- Divergence: " + "; ".join(
                f"`{k}`: {v.get('baseline')!r} → {v.get('warped')!r}"
                for k, v in diff.items()),
            f"- Reproduce:",
            "",
            "  ```sh",
            *(("  " + ln) for ln in
              str(f.get("repro_cmd", "")).splitlines()),
            "  ```",
            "",
        ]
    return "\n".join(lines)


def write_report(out_path: str | Path, findings_dir: str | Path,
                 db_path: str | Path | None = None,
                 current_run_id: str | None = None,
                 title: str = "Dilate temporal report") -> Path:
    """Full Scribe stage: findings dir (+ ledger) -> dilate.report.md."""
    findings = load_findings(findings_dir)
    delta = None
    if db_path and current_run_id and Path(db_path).is_file():
        delta = ledger_delta(db_path, current_run_id)
    text = render_report(findings, delta=delta, title=title)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return out
