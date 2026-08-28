"""Orchestrator — one idempotent, resumable pass over a hypothesis set.

Day-5 spine: the day-3/4 runner scripts' logic, promoted into the package and
made restartable. Contract:

* Every mission is executed at most once per run-state file. Progress is
  persisted (session.py) after EACH completed mission, so killing the process
  mid-run and re-invoking with the same paths resumes exactly where it died —
  finished missions are skipped, interrupted ones re-executed.
* Hypotheses are validated against the seam map (cartographer.validate)
  BEFORE any container runs; duplicate mission ids are rejected up front.
* Hard rules are inherited, not reimplemented: Rule 1 via warper/reducer,
  Rule 2 via check_warped_clock (a lying driver counts invalid_clock).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from . import cartographer, harness, ledger, reducer, session, warper

ALL_CLASSES = {"expiry", "dst_arith", "tz_naive", "calendar_math", "sched_drift"}


class OrchestratorError(RuntimeError):
    pass


def run_pipeline(*, hyps_path: str | Path, seams_path: str | Path,
                 missions_dir: str | Path, findings_dir: str | Path,
                 db_path: str | Path, state_path: str | Path,
                 repo_root: str | Path | None = None,
                 exec_driver=harness.run_driver,
                 progress: Callable[..., None] = print) -> dict:
    """hypotheses.jsonl -> missions -> warp pairs -> findings (+ ledger rows).

    Returns a summary dict: {run_id, findings, refuted, invalid_clocks,
    resumed, skipped_missions}.
    """
    root = Path(repo_root).resolve() if repo_root else _default_repo_root()
    hyps = harness.load_hypotheses(hyps_path)

    # ---- validate before spending anything (fail fast, fail cheap) --------
    if not hyps:
        raise OrchestratorError("no hypotheses to run")
    cartographer.validate(hyps, cartographer.load_seams(seams_path))
    klasses = {h.get("klass") for h in hyps}
    unknown = klasses - ALL_CLASSES
    if unknown:
        raise OrchestratorError(f"unknown class(es): {sorted(unknown)}")

    # ---- plan missions deterministically ----------------------------------
    manifests: dict[str, dict] = {}
    owners: dict[str, str] = {}
    for h in hyps:
        mid = f"M-{h['hyp_id'][-4:]}"
        if mid in manifests:
            raise ValueError(
                f"mission ids must be unique: {mid} derived from both "
                f"{owners[mid]} and {h['hyp_id']}")
        manifests[mid] = h
        owners[mid] = h["hyp_id"]

    state = session.load(state_path)
    resumed = bool(state["completed_missions"])
    todo = session.pending(sorted(manifests), state)
    skipped = len(manifests) - len(todo)

    run_id = state.get("run_id") or ledger.record_run_started(
        db_path, repo_url=str(root.name), repo_sha="")
    state = {**state, "run_id": run_id}
    session.save(state_path, state)

    if resumed and progress:
        progress(f"resuming {run_id}: {skipped} mission(s) already done, "
                 f"{len(todo)} to do")

    ledger.record_hypotheses(db_path, hyps)

    # ---- build manifests for this pass only -------------------------------
    built = {}
    for mid in todo:
        m = harness.build_manifest(missions_dir, manifests[mid], mission_id=mid,
                                   repo_root=root)
        built[mid] = m
        ledger.record_mission(db_path, mission_id=mid,
                              hypothesis_id=m["hypothesis_id"],
                              manifest_path=f"missions/{mid}/manifest.json")
        ledger.set_hypothesis_status(db_path, m["hypothesis_id"], "missioned")

    findings_written, invalid_clocks, refuted = [], 0, []
    for mid in todo:
        m = built[mid]
        baseline_cache: list = []

        def baseline_provider(_m=m, _cache=baseline_cache):
            if not _cache:
                r = exec_driver(
                    image=_m["image"], repo_hostpath=_m["repo_hostpath"],
                    cmd=_m["driver_cmd"], mission_id=f"{_m['mission_id']}-b",
                    plan_env=None)
                _cache.append(r.snapshot)
            return _cache[0]

        mission_invalid = False
        try:
            for instant in m["boundary_instants"]:
                if progress:
                    progress(f"-- {mid} ({m['klass']}) warp -> {instant}")
                try:
                    pair = warper.run_pair(
                        manifest=m, boundary_instant=instant,
                        baseline_snapshot_fn=baseline_provider,
                        exec_driver=exec_driver, missions_dir=missions_dir)
                except warper.InvalidClockError as e:
                    invalid_clocks += 1
                    ledger.set_mission_status(db_path, mid, "invalid_clock")
                    mission_invalid = True
                    if progress:
                        progress(f"   INVALID_CLOCK: {e}")
                    break

                if pair.diverged:
                    fpath = reducer.package_finding(pair, m, findings_dir,
                                                    run_id=run_id)
                    finding = json.loads(fpath.read_text(encoding="utf-8"))
                    ledger.record_finding(db_path, finding)
                    ledger.set_hypothesis_status(db_path, m["hypothesis_id"],
                                                 "confirmed")
                    findings_written.append(finding)
                    if progress:
                        progress(f"   DIVERGED: {finding['divergence'][:140]}")
                else:
                    ledger.set_hypothesis_status(db_path, m["hypothesis_id"],
                                                 "refuted")
                    refuted.append((m["hypothesis_id"], instant))
                    if progress:
                        progress("   no divergence at this instant")
        except Exception:
            # Crash mid-mission: leave it OUT of the completed set so a
            # resumed run re-executes exactly this work.
            raise
        session.mark_mission_done(state_path, mid)
        if not mission_invalid:
            ledger.set_mission_status(db_path, mid, "done")

    confirmed_klasses = {f["klass"] for f in findings_written}
    summary = {
        "run_id": run_id,
        "findings": len(findings_written),
        "refuted": len(refuted),
        "invalid_clocks": invalid_clocks,
        "classes_confirmed": sorted(confirmed_klasses),
        "resumed": resumed,
        "skipped_missions": skipped,
    }
    return summary


def _default_repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "fixtures").is_dir():
            return candidate
    raise OrchestratorError("could not locate repo root containing fixtures/")
