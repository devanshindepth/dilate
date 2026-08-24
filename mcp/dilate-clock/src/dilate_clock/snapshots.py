"""Snapshot probes — observable-state capture for warp scenarios (Task 19).

The Day-3 pipeline's only observable state was "whatever JSON the driver
printed on stdout". DST and cron scenarios need richer probes: HTTP responses
from a service running under the warped clock, SQLite row dumps from a
mission-local database. This module generalizes capture while keeping the
contract the Warper already relies on:

  take(mission_id, spec, runner) -> {"probe": <kind>, ...observed fields...}

Every probe is executed inside/against the mission container via `runner`
(default: the MCP exec path) so its observations carry the same virtual clock
as the run it evidences — a snapshot must never be taken from outside the
warped context (CONTEXT.md rule 2).
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Callable

# A runner executes a command in the mission container and returns a mapping
# with at least {"exit": int, "stdout": str}. Signature mirrors server.exec_cmd.
Runner = Callable[..., dict[str, Any]]

ProbeSpec = dict  # {"kind": "...", ...kind-specific keys...}


class SnapshotError(RuntimeError):
    pass


def _require_runner_result(result: Any) -> dict[str, Any]:
    if isinstance(result, dict):
        return result
    # ExecResult.to_dict()-style objects are fine too.
    if hasattr(result, "to_dict"):
        return result.to_dict()
    raise SnapshotError(
        f"runner returned {type(result).__name__}; expected a mapping with "
        "'exit'/'stdout'"
    )


def _parse_json_stdout(result: dict[str, Any], probe_kind: str) -> Any:
    if result.get("exit") != 0:
        raise SnapshotError(
            f"{probe_kind} probe command failed "
            f"(exit={result.get('exit')}): {str(result.get('stderr', ''))[:300]}"
        )
    stdout = result.get("stdout", "")
    brace = stdout.find("{")
    if brace == -1:
        raise SnapshotError(f"{probe_kind} probe produced no JSON: {stdout[:200]!r}")
    try:
        return json.loads(stdout[brace:])
    except json.JSONDecodeError as e:
        raise SnapshotError(f"{probe_kind} probe output is not valid JSON: {e}") from e


# --------------------------------------------------------------------------
# Probe kinds
# --------------------------------------------------------------------------

def _probe_stdout(spec: ProbeSpec, mission_id: str, runner: Runner) -> dict:
    """Capture a driver/command's JSON dump verbatim."""
    cmd = spec.get("cmd")
    if not cmd:
        raise SnapshotError("stdout probe requires 'cmd'")
    result = _require_runner_result(runner(mission_id=mission_id, cmd=cmd))
    payload = _parse_json_stdout(result, "stdout")
    return {"probe": "stdout", "payload": payload}


def _probe_http(spec: ProbeSpec, mission_id: str, runner: Runner) -> dict:
    """HTTP GET from INSIDE the mission container (urllib; no curl dep).

    The request is issued by a python one-liner in the container so it runs
    under the warped clock — headers like Date observe the virtual time.
    """
    url = spec.get("url")
    if not url:
        raise SnapshotError("http probe requires 'url'")
    field = spec.get("json_field")
    inner = (
        "import json,sys,urllib.request;"
        f"r=urllib.request.urlopen({url!r},timeout={spec.get('timeout_s', 10)});"
        "b=r.read().decode('utf-8','replace');"
        "h={k.lower():v for k,v in r.headers.items()};"
        "d=json.loads(b) if b.strip().startswith('{') else b;"
        f"print(json.dumps({{'status':r.status,'date_header':h.get('date'),'body':d}}))"
    )
    cmd = ["python", "-c", inner]
    result = _require_runner_result(runner(mission_id=mission_id, cmd=cmd))
    payload = _parse_json_stdout(result, "http")
    out = {
        "probe": "http",
        "url": url,
        "status": payload.get("status"),
        "date_header": payload.get("date_header"),
    }
    body = payload.get("body")
    if isinstance(body, dict) and field:
        out["field_value"] = body.get(field)
    elif not isinstance(body, dict):
        out["body_text"] = str(body)[:500]
    else:
        out["body"] = body
    return out


def _probe_sqlite(spec: ProbeSpec, mission_id: str, runner: Runner) -> dict:
    """Dump rows of a SQLite DB living inside the mission container."""
    db_path = spec.get("db_path")
    query = spec.get("query", "SELECT * FROM state")
    if not db_path:
        raise SnapshotError("sqlite probe requires 'db_path'")
    inner = (
        "import json,sqlite3;"
        f"c=sqlite3.connect({db_path!r});"
        f"cur=c.execute({query!r});"
        "cols=[d[0] for d in cur.description];"
        "rows=[dict(zip(cols,r)) for r in cur.fetchall()];"
        "print(json.dumps({'columns':cols,'rows':rows}))"
    )
    cmd = ["python", "-c", inner]
    result = _require_runner_result(runner(mission_id=mission_id, cmd=cmd))
    payload = _parse_json_stdout(result, "sqlite")
    return {
        "probe": "sqlite",
        "db_path": db_path,
        "query": query,
        "columns": payload.get("columns", []),
        "rows": payload.get("rows", []),
    }


_PROBES: dict[str, Callable[[ProbeSpec, str, Runner], dict]] = {
    "stdout": _probe_stdout,
    "http": _probe_http,
    "sqlite": _probe_sqlite,
}


def supported_kinds() -> list[str]:
    return sorted(_PROBES)


def take(mission_id: str, spec: ProbeSpec, runner: Runner,
         local_conn: sqlite3.Connection | None = None) -> dict:
    """Capture one observable-state snapshot per `spec`.

    kind='stdout' : {"kind":"stdout","cmd":[...]}          — JSON dump capture
    kind='http'   : {"kind":"http","url":...,"json_field"?} — GET from container
    kind='sqlite' : {"kind":"sqlite","db_path":...,"query"?}

    `local_conn` is optional and only used by kind='local_sqlite'-style host-
    side inspection; production snapshots always go through `runner` so they
    execute under the mission's warped clock.
    """
    kind = spec.get("kind")
    probe = _PROBES.get(kind)
    if probe is None:
        raise SnapshotError(
            f"unknown probe kind {kind!r}; supported: {supported_kinds()}"
        )
    if not mission_id:
        raise SnapshotError("snapshot requires a mission_id (rule 2: evidence "
                            "must be attributable to a mission clock)")
    return probe(spec, mission_id, runner)


def take_many(mission_id: str, specs: list[ProbeSpec], runner: Runner) -> list[dict]:
    """Capture several probes in order; first failure aborts (loudly)."""
    return [take(mission_id, spec, runner) for spec in specs]
