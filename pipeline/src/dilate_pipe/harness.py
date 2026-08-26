"""Harness Builder v0 — makes a hypothesis runnable inside the sandbox.

Reads `artifacts/hypotheses.jsonl`, writes one mission manifest per hypothesis
(`missions/M-*/manifest.json`), and executes the fixture's driver in the
mission container (via dilate-clock sandbox primitives) at whatever clock plan
the caller supplies. The Warper decides the clocks; the harness only knows how
to run things and prove which clock it ran under.

Day-3 scope: the driver is the fixture's own observable-state dump
(`python driver.py`, see fixtures/py-expiry/driver.py). Later stages can
generate richer drivers; the manifest contract already carries them.
"""

from __future__ import annotations

import json
import re
import shlex
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from dilate_clock import sandbox

MANIFEST_SCHEMA = "dilate.mission-manifest/1"
_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class HarnessError(RuntimeError):
    pass


def load_hypotheses(path: str | Path) -> list[dict]:
    """Parse hypotheses.jsonl (one JSON object per line)."""
    hyps = []
    for i, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            hyps.append(json.loads(line))
        except json.JSONDecodeError as e:
            raise HarnessError(f"{path}:{i}: not valid JSON: {e}") from e
    return hyps


def build_manifest(missions_dir: str | Path, hyp: dict, mission_id: str,
                   repo_root: str | Path | None = None) -> dict:
    """Write missions/<mission_id>/manifest.json and return the parsed dict."""
    if not _ID_RE.match(mission_id):
        raise ValueError(f"unsafe mission id: {mission_id!r}")
    root = Path(repo_root).resolve() if repo_root else _default_repo_root()
    repo_hostpath = (root / hyp["fixture"]).resolve()
    if not repo_hostpath.is_dir():
        raise HarnessError(f"fixture directory missing: {repo_hostpath}")

    manifest = {
        "schema": MANIFEST_SCHEMA,
        "mission_id": mission_id,
        "hypothesis_id": hyp["hyp_id"],
        "klass": hyp.get("klass", ""),
        "claim": hyp["claim"],
        "seam_ids": hyp.get("seam_ids", []),
        "boundary_instants": hyp.get("boundary_instants", []),
        "priority": float(hyp.get("priority", 0.5)),
        "image": "dilate/base:latest",
        "workspace": "/workspace",
        # Forward slashes: portable across PowerShell/cmd/git-bash for -v mounts
        # and repro commands (server.py applies the same normalization).
        "repo_hostpath": repo_hostpath.as_posix(),
        "driver_cmd": shlex.split(hyp.get("driver_hint", _default_driver(hyp))),
    }
    mdir = Path(missions_dir) / mission_id
    mdir.mkdir(parents=True, exist_ok=True)
    (mdir / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest


def _default_repo_root() -> Path:
    # pipeline/src/dilate_pipe/harness.py → parents[2] is the repo root
    here = Path(__file__).resolve()
    for candidate in here.parents:
        if (candidate / "fixtures").is_dir():
            return candidate
    raise HarnessError("could not locate repo root containing fixtures/")


def _default_driver(hyp: dict) -> str:
    """Default driver command per language (day-6: JS fixtures use node)."""
    fixture = str(hyp.get("fixture", ""))
    return "node driver.js" if fixture.startswith("fixtures/js-") \
        else "python driver.py"


@dataclass
class DriverResult:
    exit_code: int
    stdout: str
    stderr: str
    cmd: list[str]
    snapshot: dict


Runner = Callable[..., sandbox.ExecResult]


def run_driver(image: str, repo_hostpath: str, cmd: list[str], mission_id: str,
               plan_env: dict[str, str] | None, runner: Runner = sandbox.run_mission,
               timeout_s: int = 120) -> DriverResult:
    """Run the driver once in the mission image; require a JSON snapshot on stdout.

    A run that exits nonzero or emits unparsable output is a broken harness,
    not evidence — raise instead of returning something that could be mistaken
    for an executed observation.
    """
    try:
        result = runner(
            image=image,
            cmd=cmd,
            plan_env=dict(plan_env or {}),
            extra_env={"DILATE_MISSION_ID": mission_id},
            mounts=[(repo_hostpath, "/workspace")],
            workdir="/workspace",
            name=f"dilate-{mission_id}-{id(object()) & 0xFFFFFF:x}",
            timeout_s=timeout_s,
        )
    except sandbox.SandboxError as e:
        raise HarnessError(f"driver exec failed: {e}") from e
    if result.exit_code != 0:
        raise HarnessError(
            f"driver exited {result.exit_code}: {result.stderr.strip()[:400]}"
        )
    brace = result.stdout.find("{")
    if brace == -1:
        raise HarnessError(f"driver produced no JSON snapshot: {result.stdout[:200]!r}")
    try:
        snapshot = json.loads(result.stdout[brace:])
    except json.JSONDecodeError as e:
        raise HarnessError(f"driver snapshot is not valid JSON: {e}") from e
    return DriverResult(
        exit_code=result.exit_code,
        stdout=result.stdout,
        stderr=result.stderr,
        cmd=result.cmd,
        snapshot=snapshot,
    )


def validate_env(env: dict[str, str], warped: bool, stderr: str = "") -> list[str]:
    """Hard rule 2: prove which clock a run used. Returns a list of problems.

    - every run must carry DILATE_MISSION_ID (entrypoint guard also enforces);
    - a warped run must have DILATE_EPOCH AND the shim's ACTIVE banner on stderr;
    - a baseline run must NOT claim to be warped.
    """
    problems: list[str] = []
    if not env.get("DILATE_MISSION_ID"):
        problems.append("env lacks DILATE_MISSION_ID — untracked stray run")
    if warped:
        if not env.get("DILATE_EPOCH"):
            problems.append("warped run env lacks DILATE_EPOCH")
        if "[dilate-shim] ACTIVE" not in stderr:
            problems.append("shim banner '[dilate-shim] ACTIVE' absent from stderr "
                            "— warped run may have silently fallen back to wall clock")
    elif env.get("DILATE_EPOCH"):
        problems.append("baseline run carries DILATE_EPOCH — mislabeled as unwarped")
    return problems
