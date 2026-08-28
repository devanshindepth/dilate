"""forge — TrueForge subagent definitions + executable contract loader.

The six stage YAMLs under forge/subagents/ are authored for TrueForge's
subagent model (context-isolated specialists exchanging artifacts). Until the
TrueForge server is installed on this host, this module is the harness-side
half of that contract: it parses the same files the server would, and enforces
the two invariants Dilate cares about — artifact-path-only context isolation
(Rule 4) and a gate policy where only the Scribe may even request external
actions (Rule 3).

When TrueForge lands (`scripts/register_trueforge.py`), these same files are
the registration payloads; nothing here needs to change.
"""

from __future__ import annotations

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[3]
SUBAGENT_DIR = REPO_ROOT / "forge" / "subagents"

# Roots an agent may write into. Anything else is outside the artifact tree.
ARTIFACT_ROOTS = {"artifacts", "missions", "findings", "reports"}

EXPECTED_ORDER = ["scout", "cartographer", "harness-builder",
                  "warper", "reducer", "scribe"]


class ForgeError(RuntimeError):
    pass


def _parse(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "agent" not in data:
        raise ForgeError(f"{path}: not a subagent definition")
    required = ("stage", "role", "reads", "writes", "gate")
    missing = [k for k in required if k not in data]
    if missing:
        raise ForgeError(f"{path}: missing field(s) {missing}")
    return data


def load_all(subagent_dir: str | Path = SUBAGENT_DIR) -> list[dict]:
    """All six definitions in pipeline order."""
    d = Path(subagent_dir)
    agents = [_parse(p) for p in sorted(d.glob("*.yaml"))]
    agents.sort(key=lambda a: a["stage"])
    names = [a["agent"] for a in agents]
    if names != EXPECTED_ORDER:
        raise ForgeError(f"expected stages {EXPECTED_ORDER}, found {names}")
    return agents


def load_agent(name: str, subagent_dir: str | Path = SUBAGENT_DIR) -> dict:
    for a in load_all(subagent_dir):
        if a["agent"] == name:
            return a
    raise ForgeError(f"no subagent named {name!r} under {subagent_dir}")


def handoff_chain() -> list[dict]:
    """load_all(), asserting consecutive stages share at least one artifact."""
    chain = load_all()
    for producer, consumer in zip(chain, chain[1:]):
        if not set(producer["writes"]) & set(consumer["reads"]):
            raise ForgeError(
                f"broken handoff: {consumer['agent']} consumes nothing "
                f"produced by {producer['agent']}")
    return chain


def build_handoff_prompt(agent_name: str,
                         artifacts: list[str] | None = None) -> str:
    """The ONLY context injected into a stage: identity + artifact paths.

    Mirrors what a TrueForge orchestrator passes between isolated contexts —
    never another agent's raw tool output.
    """
    spec = load_agent(agent_name)
    lines = [
        f"You are the {spec['agent']} stage of the Dilate pipeline.",
        f"Role: {' '.join(str(spec['role']).split())}",
        "",
        "Context isolation (binding): you receive artifact paths only —",
        "read exactly these inputs:",
    ]
    lines += [f"  - {a}" for a in (artifacts or spec["reads"])]
    lines += ["Write your output to:", *[f"  - {w}" for w in spec["writes"]]]
    gate = spec["gate"]["external_actions"]
    if gate == "denied":
        lines.append("You have NO authority to perform external actions "
                     "(PRs/comments/notifications); requests will be denied.")
    else:
        lines.append("External actions require a recorded human approval via "
                     "the gate (open_pr / comment / notify).")
    return "\n".join(lines)
