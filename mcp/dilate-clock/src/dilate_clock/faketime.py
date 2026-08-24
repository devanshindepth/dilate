"""Build environment plans that put a sandbox mission at a chosen virtual time.

Two coordinated layers (see CONTEXT.md architecture notes):

1. OS layer      — libfaketime via LD_PRELOAD: warps every libc `clock_gettime`
                   caller in the container (python, node, compiled tools).
2. Library layer — language shims (sitecustomize.py / dilate-shim.js) honoring
                   DILATE_EPOCH / DILATE_RATE / DILATE_MODE: needed because some
                   libraries cache clocks at import time and because 'flowing'
                   time with clean semantics is easier at library level.

Precedence rule: if the shim is active it wins over libfaketime for
datetime-level calls; both are anchored to the SAME epoch so they agree.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from . import timeline

# Debian bookworm (python:*-slim base) multiarch path for libfaketime.
LIBFAKETIME_PATH = "/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1"

# Library-layer JS shim, baked into the base image (sandbox/Dockerfile).
JS_SHIM_PATH = "/opt/dilate/shims/dilate-shim.js"


@dataclass
class ClockPlan:
    """Everything needed to run a mission container at a virtual instant."""

    mode: str                      # 'fixed' | 'flow'
    effective_instant: datetime    # tz-aware position of the virtual clock at t0
    zone: str | None               # IANA zone if one was named, else None
    env: dict[str, str] = field(default_factory=dict)


def _common_env(epoch: datetime, zone: str | None, mode: str, rate: float | None) -> dict[str, str]:
    env = {
        "LD_PRELOAD": LIBFAKETIME_PATH,
        "FAKETIME_NO_CACHE": "1",
        "DILATE_EPOCH": timeline.iso(epoch),
        "DILATE_MODE": mode,
    }
    # TZ drives how libfaketime (and everything libc-based) renders wall time.
    # A named zone passes through as its IANA name; a bare numeric offset is
    # converted to the POSIX form glibc expects. Either way FAKETIME's wall
    # string renders in exactly the zone the caller asked for.
    if zone:
        env["TZ"] = zone
        env["DILATE_TZ"] = zone
    elif epoch.utcoffset() is not None:
        env["TZ"] = timeline.posix_tz(epoch.utcoffset())
    if rate is not None and rate != 1.0:
        env["DILATE_RATE"] = f"{rate:g}"
    # Library layer, JS: preload the dilate shim into every Node process so
    # `Date` honors the virtual clock (day-6 JS support). Inert when the
    # process isn't Node; required for the shim-banner Rule-2 witness.
    if "NODE_OPTIONS" in env:
        env["NODE_OPTIONS"] += f" --require {JS_SHIM_PATH}"
    else:
        env["NODE_OPTIONS"] = f"--require {JS_SHIM_PATH}"
    return env


def freeze(instant: str) -> ClockPlan:
    """Pin the clock at an instant forever ('fixed').

    Accepts '2027-03-01T01:30:00+05:30', '...Z', or '...[America/New_York]'.
    """
    dt, zone = timeline.parse_instant_with_zone(instant)
    env = _common_env(dt, zone, mode="fixed", rate=None)
    env["FAKETIME"] = timeline.wall_string(dt)
    return ClockPlan(mode="fixed", effective_instant=dt, zone=zone, env=env)


def flow(instant: str, rate: float = 1.0) -> ClockPlan:
    """Start the clock at an instant and let it run (optionally sped up).

    rate=2.0 means virtual time advances twice as fast as wall time — how
    Dilate crosses a DST fold in seconds instead of months.
    """
    if rate <= 0:
        raise ValueError("rate must be positive")
    dt, zone = timeline.parse_instant_with_zone(instant)
    env = _common_env(dt, zone, mode="flow", rate=rate)
    faketime_val = f"@{timeline.wall_string(dt)}"
    if rate != 1.0:
        faketime_val += f" i{rate:g}"
    env["FAKETIME"] = faketime_val
    return ClockPlan(mode="flow", effective_instant=dt, zone=zone, env=env)


def step(plan: ClockPlan, delta: str) -> ClockPlan:
    """Advance (or rewind with a negative ISO duration) a plan's clock and
    rebuild its env. Stepping a 'fixed' plan jumps the frozen instant."""
    if delta.startswith("-"):
        new_dt = plan.effective_instant - timeline.parse_duration(delta[1:])
    else:
        new_dt = timeline.advance(plan.effective_instant, delta)
    rate = float(plan.env.get("DILATE_RATE", "1"))
    if plan.zone:
        # Wall time in a named zone keeps the bracket syntax lossless.
        target = f"{new_dt.strftime('%Y-%m-%dT%H:%M:%S')}[{plan.zone}]"
    else:
        target = new_dt.isoformat()
    return flow(target, rate) if plan.mode == "flow" else freeze(target)
