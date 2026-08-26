"""Reducer v0 — package an executed divergence as a finding.

Trivial by design (Day 3): the minimal repro of a Day-3 finding IS the mission
itself — one docker command at the warped instant against the fixture driver —
so "reduction" means packaging that command plus the executed evidence pair.
Classification/severity defaults come from the bug class; confidence is high
because the evidence is an executed behavioral differential, not a lint hit.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import warper

# Per-class severity floors for confirmed (executed) findings.
CLASS_SEVERITY = {
    "expiry": "high",        # silent access/entitlement loss
    "dst_arith": "medium",
    "tz_naive": "medium",
    "calendar_math": "medium",
    "sched_drift": "medium",
}
DEFAULT_SEVERITY = "medium"


def _next_finding_id(findings_dir: Path) -> str:
    highest = 0
    if findings_dir.exists():
        for p in findings_dir.glob("F-*.json"):
            try:
                highest = max(highest, int(p.stem.split("-")[1]))
            except (IndexError, ValueError):
                continue
    return f"F-{highest + 1:04d}"


def _repro_cmd(manifest: dict, t_warped: str) -> str:
    """One docker invocation reproducing the divergence: freeze FAKETIME at the
    boundary instant, run the driver, compare with an unwarped run.

    Sets BOTH clock layers (FAKETIME for libfaketime and DILATE_EPOCH/DILATE_MODE
    for the shim + entrypoint banner) so a warped repro never prints
    'clock=REAL_TIME' — Rule 2 applies to repro commands too. TZ is pinned to
    the instant's own zone (IANA name or POSIX offset form) so libfaketime's
    wall string is interpreted in the SAME zone the epoch was written in —
    otherwise the OS layer would silently disagree with the shim layer."""
    epoch, zone = warper.faketime.timeline.parse_instant_with_zone(t_warped)
    wall = warper.faketime.timeline.wall_string(epoch)
    tz_env = zone or warper.faketime.timeline.posix_tz(epoch.utcoffset())
    return (
        f'docker run --rm -v "{manifest["repo_hostpath"]}:/workspace" -w /workspace '
        f'-e DILATE_MISSION_ID=repro-{manifest["mission_id"]} '
        f'-e LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1 '
        f'-e FAKETIME_NO_CACHE=1 -e "FAKETIME={wall}" '
        f'-e "TZ={tz_env}" '
        f'-e DILATE_EPOCH="{epoch.isoformat()}" -e DILATE_MODE=fixed '
        f'{manifest["image"]} ' + " ".join(manifest["driver_cmd"])
    )


def package_finding(pair: warper.RunPair, manifest: dict, findings_dir: str | Path,
                    run_id: str, severity: str | None = None,
                    confidence: float | None = None) -> Path:
    """Write findings/F-*.json (+ sibling evidence file) from a divergent pair."""
    if not pair.diverged or not pair.diff:
        raise ValueError(
            f"{pair.run_id}: no divergence between baseline and warped snapshots — "
            "Rule 1 forbids packaging a finding without executed proof"
        )

    fid = _next_finding_id(Path(findings_dir))
    baseline, warped = pair.runs[0], pair.runs[1]

    klass = manifest.get("klass") or ""
    sev = severity or CLASS_SEVERITY.get(klass, DEFAULT_SEVERITY)
    conf = confidence if confidence is not None else min(0.99, 0.90 + 0.09 * float(
        manifest.get("priority", 0.5)))

    divergence = "; ".join(
        f"{k}: {v['baseline']!r} -> {v['warped']!r}" for k, v in pair.diff.items()
    )
    title = manifest.get("claim") or divergence

    evidence = {
        "schema": "dilate.evidence/1",
        "finding_id": fid,
        "run_id": run_id,
        "run_pair": pair.run_id,
        "hypothesis_id": pair.hypothesis_id,
        "diff": pair.diff,
        "runs": [
            {
                "label": r.label,
                "effective_instant": r.effective_instant,
                "clock_mode": r.clock_mode,
                "env_used": r.env_used,
                "exit_code": r.exit_code,
                "stderr_tail": r.stderr[-500:],
                "snapshot": r.snapshot,
            }
            for r in (baseline, warped)
        ],
    }
    fdir = Path(findings_dir)
    fdir.mkdir(parents=True, exist_ok=True)
    ev_path = fdir / f"{fid}.evidence.json"
    ev_path.write_text(json.dumps(evidence, indent=2), encoding="utf-8")

    finding = {
        "id": fid,
        "run_id": run_id,
        "mission_id": pair.mission_id,
        "hypothesis_id": pair.hypothesis_id,
        "seam_ids": manifest.get("seam_ids", []),
        "klass": klass,
        "title": title,
        "t_baseline": baseline.effective_instant,
        "t_warped": pair.boundary_instant,
        "divergence": divergence,
        "repro_cmd": _repro_cmd(manifest, pair.boundary_instant),
        "severity": sev,
        "confidence": round(conf, 2),
        "reducer_evidence_path": str(ev_path),
        "human_status": "unreviewed",
    }
    out = fdir / f"{fid}.json"
    out.write_text(json.dumps(finding, indent=2), encoding="utf-8")
    return out
