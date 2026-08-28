"""Durable run-state for pipeline sessions (Task 23).

The temporal ledger stores domain facts; this tiny JSON file stores PROGRESS:
which missions finished and which run they belong to. The orchestrator touches
it after every completed mission with an atomic replace, so killing the
process mid-run never loses the "already done" set — on restart the to-do list
is rebuilt from disk instead of from hope.
"""

from __future__ import annotations

import json
import os
from pathlib import Path


def _blank() -> dict:
    return {"run_id": None, "completed_missions": []}


def load(path: str | Path) -> dict:
    """Read run state; a missing or corrupt file means a fresh start."""
    p = Path(path)
    if not p.exists():
        return _blank()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return _blank()
    return {
        "run_id": data.get("run_id"),
        "completed_missions": list(data.get("completed_missions", [])),
    }


def save(path: str | Path, state: dict) -> Path:
    """Atomic write (tmp + replace) so a crash can't tear the file."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    os.replace(tmp, p)
    return p


def mark_mission_done(path: str | Path, mission_id: str) -> dict:
    """Record one finished mission (idempotent, crash-safe)."""
    state = load(path)
    if mission_id not in state["completed_missions"]:
        state["completed_missions"].append(mission_id)
        save(path, state)
    return state


def pending(all_ids: list[str], state: dict) -> list[str]:
    """The still-to-do slice, preserving deterministic order."""
    done = set(state["completed_missions"])
    return [i for i in all_ids if i not in done]
