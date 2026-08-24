"""Dilate Clock MCP server.

Exposes virtual-time control over sandboxed missions as first-class agent
tools. Registered with TrueForge as the `dilate-clock` MCP server; every tool
returns JSON-serializable dicts.

Design notes:
- Tools are tiny and composable: warp/step/set_tz mutate a mission's ClockPlan,
  exec runs commands under it. State persists in-process per mission.
- Every exec result records the effective virtual instant it ran at — evidence
  must always be attributable to a clock position (CONTEXT.md rule 2).
"""

from __future__ import annotations

import uuid
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import faketime, sandbox, snapshots

mcp = FastMCP("dilate-clock")

# mission_id -> {"plan": ClockPlan, "image": str, "mounts": [...]}
_MISSIONS: dict[str, dict] = {}

DEFAULT_IMAGE = "dilate/base:latest"
REPO_ROOT = Path(__file__).resolve().parents[3]  # .../dilate


def _get_mission(mission_id: str) -> dict:
    if mission_id not in _MISSIONS:
        raise ValueError(f"unknown mission {mission_id!r}; call sandbox.create first")
    return _MISSIONS[mission_id]


def _require_docker() -> None:
    if not sandbox.daemon_running():
        raise RuntimeError("docker daemon is not running — start Docker Desktop")


@mcp.tool()
def sandbox_create(repo_path: str, image: str = DEFAULT_IMAGE) -> dict:
    """Create a sandboxed mission for a repository checkout on the host."""
    _require_docker()
    repo = Path(repo_path).resolve()
    if not repo.is_dir():
        raise ValueError(f"repo path does not exist: {repo}")
    mission_id = f"M-{uuid.uuid4().hex[:8]}"
    _MISSIONS[mission_id] = {
        "plan": None,
        "image": image,
        "mounts": [(str(repo).replace("\\", "/"), "/workspace")],
        "repo": str(repo),
    }
    return {
        "mission_id": mission_id,
        "repo": str(repo),
        "workspace": "/workspace",
        "clock": "REAL_TIME (unwarped baseline until clock.warp is called)",
    }


@mcp.tool()
def sandbox_destroy(mission_id: str) -> dict:
    """Tear down a mission (containers are --rm one-shots; this clears state)."""
    _MISSIONS.pop(mission_id, None)
    return {"mission_id": mission_id, "status": "destroyed"}


@mcp.tool()
def clock_warp(mission_id: str, instant: str, mode: str = "freeze", rate: float = 1.0) -> dict:
    """Set the mission's virtual clock to an instant.

    `instant` must be timezone-aware ISO-8601 ('2027-03-01T01:30:00+05:30',
    '...Z', or '...[America/New_York]'). mode='freeze' pins time;
    mode='flow' lets it advance (rate multiplies its speed).
    """
    mission = _get_mission(mission_id)
    plan = faketime.freeze(instant) if mode == "freeze" else faketime.flow(instant, rate)
    mission["plan"] = plan
    return {
        "mission_id": mission_id,
        "mode": plan.mode,
        "effective_instant": timeline_iso(plan.effective_instant),
        "zone": plan.zone,
    }


@mcp.tool()
def clock_step(mission_id: str, delta: str) -> dict:
    """Advance the virtual clock by an ISO-8601 duration (e.g. 'PT1H', 'P1D').
    Negative durations rewind."""
    mission = _get_mission(mission_id)
    if mission["plan"] is None:
        raise ValueError("clock not warped yet; call clock.warp first")
    mission["plan"] = faketime.step(mission["plan"], delta)
    plan = mission["plan"]
    return {"mission_id": mission_id, "effective_instant": timeline_iso(plan.effective_instant)}


@mcp.tool()
def clock_set_tz(mission_id: str, tz: str) -> dict:
    """Set the container timezone by IANA name (e.g. 'Pacific/Kiritimati')."""
    _get_mission(mission_id)
    # Applied at exec time via TZ env; validated here against zoneinfo.
    from zoneinfo import ZoneInfo

    ZoneInfo(tz)  # raises on unknown zones — good
    mission = _get_mission(mission_id)
    mission["tz_override"] = tz
    return {"mission_id": mission_id, "tz": tz}


@mcp.tool()
def exec_cmd(mission_id: str, cmd: list[str], env: dict[str, str] | None = None) -> dict:
    """Run one command inside the mission container under the current clock."""
    mission = _get_mission(mission_id)
    _require_docker()
    plan_env: dict[str, str] = {}
    plan = mission.get("plan")
    if plan is not None:
        plan_env = dict(plan.env)
    extra = dict(env or {})
    extra.setdefault("DILATE_MISSION_ID", mission_id)
    tz_override = mission.get("tz_override")
    if tz_override:
        extra.setdefault("TZ", tz_override)
    result = sandbox.run_mission(
        image=mission["image"],
        cmd=cmd,
        plan_env=plan_env,
        extra_env=extra,
        mounts=mission["mounts"],
        name=f"dilate-{mission_id}-{uuid.uuid4().hex[:6]}",
    )
    out = result.to_dict()
    out["effective_instant"] = timeline_iso(plan.effective_instant) if plan else "REAL_TIME"
    return out


def timeline_iso(dt) -> str:
    from . import timeline

    return timeline.iso(dt)


def _exec_impl(mission_id: str, cmd: list[str], env: dict[str, str] | None = None) -> dict:
    mission = _get_mission(mission_id)
    _require_docker()
    plan_env: dict[str, str] = {}
    plan = mission.get("plan")
    if plan is not None:
        plan_env = dict(plan.env)
    extra = dict(env or {})
    extra.setdefault("DILATE_MISSION_ID", mission_id)
    tz_override = mission.get("tz_override")
    if tz_override:
        extra.setdefault("TZ", tz_override)
    result = sandbox.run_mission(
        image=mission["image"],
        cmd=cmd,
        plan_env=plan_env,
        extra_env=extra,
        mounts=mission["mounts"],
        name=f"dilate-{mission_id}-{uuid.uuid4().hex[:6]}",
    )
    out = result.to_dict()
    out["effective_instant"] = timeline_iso(plan.effective_instant) if plan else "REAL_TIME"
    return out


@mcp.tool()
def snapshot_take(mission_id: str, probe_spec: dict) -> dict:
    """Capture observable state from inside the mission's warped context.

    probe_spec.kind selects the probe:
      'stdout' — {"kind":"stdout","cmd":[...]}: run a command, capture its
                 JSON dump (the driver-snapshot pattern, generalized);
      'http'   — {"kind":"http","url":...,"json_field"?}: GET from INSIDE the
                 container (urllib), so Date headers observe the virtual clock;
      'sqlite' — {"kind":"sqlite","db_path":...,"query"?}: dump rows of a DB
                 living in the mission container.
    """
    _get_mission(mission_id)  # must be a known mission (rule 2 attribution)
    try:
        return snapshots.take(
            mission_id, probe_spec,
            runner=lambda mid, cmd: _exec_impl(mid, cmd),
        )
    except snapshots.SnapshotError as e:
        raise ValueError(str(e)) from e


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
