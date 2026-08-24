"""Docker-backed sandbox execution for Dilate missions.

Model: every mission command is a one-shot `docker run --rm` invocation whose
environment carries the current ClockPlan (libfaketime + shims). Warping =
rebuilding env and running again — no long-lived containers to babysit during
the hackathon (a persistent-container mode can come later without changing
the MCP surface).

All docker interaction lives behind small functions so tests can exercise the
pure argv builder without a daemon.
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


class SandboxError(RuntimeError):
    pass


def daemon_running() -> bool:
    try:
        r = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=20,
        )
        return r.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def build_run_args(
    image: str,
    cmd: list[str],
    env: dict[str, str],
    mounts: list[tuple[str, str]] | None = None,
    workdir: str = "/workspace",
    name: str | None = None,
) -> list[str]:
    """Pure argv builder for `docker run` — unit-testable without docker."""
    argv = ["docker", "run", "--rm"]
    if name:
        argv += ["--name", name]
    argv += ["-w", workdir]
    for host, cont in mounts or []:
        # Native Windows python.exe -> docker: forward-slash drive paths bind fine.
        argv += ["-v", f"{host}:{cont}"]
    for k, v in env.items():
        argv += ["-e", f"{k}={v}"]
    argv.append(image)
    argv += list(cmd)
    return argv


@dataclass
class ExecResult:
    exit_code: int
    stdout: str
    stderr: str
    cmd: list[str]

    def to_dict(self) -> dict:
        return {"exit": self.exit_code, "stdout": self.stdout, "stderr": self.stderr}


def run_mission(
    image: str,
    cmd: list[str],
    plan_env: dict[str, str] | None = None,
    extra_env: dict[str, str] | None = None,
    mounts: list[tuple[str, str]] | None = None,
    workdir: str = "/workspace",
    name: str | None = None,
    timeout_s: int = 180,
) -> ExecResult:
    """Run one command in the mission image with merged clock env."""
    merged: dict[str, str] = {}
    merged.update(plan_env or {})
    merged.update(extra_env or {})
    argv = build_run_args(image, cmd, merged, mounts, workdir, name)
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout_s)
    except subprocess.TimeoutExpired as e:
        raise SandboxError(f"mission exec timed out after {timeout_s}s: {' '.join(cmd)}") from e
    except OSError as e:
        raise SandboxError(f"failed to launch docker: {e}") from e
    return ExecResult(proc.returncode, proc.stdout, proc.stderr, argv)


def image_exists(image: str) -> bool:
    r = subprocess.run(
        ["docker", "image", "inspect", image],
        capture_output=True, text=True, timeout=30,
    )
    return r.returncode == 0


def save_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path
