"""Warper core — executed differential evidence at two clock positions.

For each mission: one baseline run at T0 (real clock) and one warped run per
boundary instant T′ (frozen virtual clock), each dumping the driver's JSON
snapshot. Emits `missions/M-*/runs/*.json` with raw evidence.

Hard rule 2: a warped run that cannot PROVE it ran on the virtual clock
(shim banner + moved clock) raises InvalidClockError — it must never be
mistaken for a real-time run, and never silently downgraded.
Hard rule 1: a finding exists only where two executed runs diverge; identical
snapshots are recorded as no-divergence, not as bugs.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

from dilate_clock import faketime

from . import harness

# Snapshot fields that differ on every run by construction and carry no
# behavioral meaning — excluded from divergence diffs.
VOLATILE_KEYS = {"clock_now", "run_id", "started_at", "pid"}


class InvalidClockError(RuntimeError):
    """A warped run could not prove it ran on the virtual clock."""


@dataclass
class RunRecord:
    label: str                    # 'baseline' | 'warped'
    effective_instant: str        # ISO instant the run's clock was at
    clock_mode: str               # 'real' | 'freeze' | 'flow'
    env_used: dict                # warp-relevant env actually applied
    exit_code: int
    stderr: str
    snapshot: dict


@dataclass
class RunPair:
    run_id: str
    mission_id: str
    hypothesis_id: str
    boundary_instant: str
    runs: list[RunRecord] = field(default_factory=list)
    diff: dict | None = None
    diverged: bool = False


def check_warped_clock(env: dict, stderr: str, snapshot: dict) -> list[str]:
    """Prove a warped run really ran warped. Returns [] when proven;
    raises InvalidClockError otherwise (never silently downgraded).

    Three witnesses are required:
      1. DILATE_EPOCH present in the run env,
      2. the shim's ACTIVE banner on stderr (library layer activated), and
      3. the snapshot's own clock reading sitting at the warped epoch
         (the observed clock actually moved).
    """
    problems: list[str] = []
    epoch = env.get("DILATE_EPOCH")
    if not epoch:
        problems.append("warped run env lacks DILATE_EPOCH")
    if "[dilate-shim] ACTIVE" not in stderr:
        problems.append(
            "shim banner '[dilate-shim] ACTIVE' absent from stderr — warped run "
            "may have silently fallen back to wall clock"
        )
    observed = str(snapshot.get("clock_now", ""))
    if epoch and observed and not _clock_matches_epoch(observed, epoch):
        problems.append(
            f"snapshot clock {observed!r} is not at/near warped epoch {epoch!r}"
        )
    if problems:
        raise InvalidClockError("; ".join(problems))
    return []


def _clock_matches_epoch(observed: str, epoch: str, slack_s: float = 5.0) -> bool:
    """True when the naive observed wall time matches the epoch's local wall
    time (shim contract: naive callers get the base's own wall representation)
    within a small slack for flowing clocks."""
    try:
        e = datetime.fromisoformat(epoch)
        o = datetime.fromisoformat(observed)
    except ValueError:
        return False
    if o.tzinfo is not None and e.tzinfo is not None:
        return abs((o - e).total_seconds()) <= slack_s
    # Compare wall fields for naive observations.
    fields = ("year", "month", "day", "hour", "minute", "second")
    eo = {f: getattr(e, f) for f in fields}
    oo = {f: getattr(o, f) for f in fields}
    if eo == oo:
        return True
    # Flowing clocks may have drifted a few seconds past the epoch.
    delta = abs((o.replace(tzinfo=None) - e.replace(tzinfo=None)).total_seconds())
    return delta <= slack_s


def diff_snapshots(baseline: dict, warped: dict) -> dict:
    """Field-by-field diff of two snapshots, volatile keys excluded."""
    out: dict = {}
    for key in sorted(set(baseline) | set(warped)):
        if key in VOLATILE_KEYS:
            continue
        if baseline.get(key) != warped.get(key):
            out[key] = {"baseline": baseline.get(key), "warped": warped.get(key)}
    return out


def cached_baseline(fn: Callable[[], dict]) -> Callable[[], dict]:
    """Memoize a baseline-snapshot provider so ONE real-clock baseline is
    reused across every boundary instant of a mission."""

    def wrapper():
        if not wrapper.cached:  # type: ignore[attr-defined]
            wrapper.cached = fn()  # type: ignore[attr-defined]
        return wrapper.cached  # type: ignore[attr-defined]

    wrapper.cached = None  # type: ignore[attr-defined]
    return wrapper


ExecDriver = Callable[..., harness.DriverResult]


def run_pair(manifest: dict, boundary_instant: str,
             baseline_snapshot_fn: Callable[[], dict],
             exec_driver: ExecDriver = harness.run_driver,
             missions_dir: str | Path | None = None,
             clock_mode: str = "freeze") -> RunPair:
    """Baseline T0 + warped T′ against the same manifest.

    `baseline_snapshot_fn` lets callers reuse ONE baseline across many boundary
    instants (the fixture repo is read-only in the sandbox; the baseline cannot
    change between warps).
    """
    mission_id = manifest["mission_id"]

    base_snap = baseline_snapshot_fn()
    baseline = RunRecord(
        label="baseline",
        effective_instant=str(base_snap.get("clock_now", "unknown")),
        clock_mode="real",
        env_used={"DILATE_MISSION_ID": mission_id},
        exit_code=0,
        stderr="",
        snapshot=base_snap,
    )

    plan = faketime.freeze(boundary_instant) if clock_mode == "freeze" else \
        faketime.flow(boundary_instant)
    warped_result = exec_driver(
        image=manifest["image"],
        repo_hostpath=manifest["repo_hostpath"],
        cmd=manifest["driver_cmd"],
        mission_id=f"{mission_id}-w",
        plan_env=plan.env,
    )
    problems = check_warped_clock(plan.env, warped_result.stderr, warped_result.snapshot)
    if problems:
        raise InvalidClockError(f"{mission_id} @ {boundary_instant}: " + "; ".join(problems))

    warped = RunRecord(
        label="warped",
        effective_instant=faketime.timeline.iso(plan.effective_instant),
        clock_mode=plan.mode,
        env_used={k: v for k, v in plan.env.items()
                  if k in ("DILATE_EPOCH", "DILATE_MODE", "DILATE_RATE", "TZ")},
        exit_code=warped_result.exit_code,
        stderr=warped_result.stderr.strip(),
        snapshot=warped_result.snapshot,
    )

    pair = RunPair(
        run_id=f"{mission_id}-{uuid.uuid4().hex[:6]}",
        mission_id=mission_id,
        hypothesis_id=manifest["hypothesis_id"],
        boundary_instant=boundary_instant,
        runs=[baseline, warped],
    )
    pair.diff = diff_snapshots(base_snap, warped.snapshot)
    pair.diverged = bool(pair.diff)

    if missions_dir is not None:
        _write_runs_json(missions_dir, pair, manifest)
    return pair


def _write_runs_json(missions_dir: str | Path, pair: RunPair, manifest: dict) -> Path:
    rdir = Path(missions_dir) / pair.mission_id / "runs"
    rdir.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "dilate.runs/1",
        "run_id": pair.run_id,
        "mission_id": pair.mission_id,
        "hypothesis_id": pair.hypothesis_id,
        "klass": manifest.get("klass", ""),
        "claim": manifest.get("claim", ""),
        "seam_ids": manifest.get("seam_ids", []),
        "boundary_instant": pair.boundary_instant,
        "diverged": pair.diverged,
        "diff": pair.diff or {},
        "runs": [
            {
                "label": r.label,
                "effective_instant": r.effective_instant,
                "clock_mode": r.clock_mode,
                "env_used": r.env_used,
                "exit_code": r.exit_code,
                "stderr": r.stderr[-2000:],
                "snapshot": r.snapshot,
            }
            for r in pair.runs
        ],
    }
    path = rdir / f"{pair.run_id}.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
