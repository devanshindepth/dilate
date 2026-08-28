"""Task 20 — forge/: six TrueForge subagent definitions + loader.

TrueForge proper isn't installed on this host yet, so the definitions live as
versioned YAML under forge/subagents/ and a loader (dilate_pipe.forge) makes
their CONTRACT executable today:

* exactly the six stages, in pipeline order;
* every agent exchanges state ONLY via artifact paths (Rule 4);
* every agent's writes stay inside the artifact tree;
* only Scribe may request gated external actions — everyone else is denied;
* each stage consumes something its predecessor actually produces.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dilate_pipe import forge  # noqa: E402


def test_all_six_agents_defined_in_order():
    agents = forge.load_all()
    assert [a["agent"] for a in agents] == [
        "scout", "cartographer", "harness-builder",
        "warper", "reducer", "scribe",
    ]
    assert [a["stage"] for a in agents] == [1, 2, 3, 4, 5, 6]


def test_every_agent_passes_only_artifact_paths():
    for a in forge.load_all():
        assert a["context_isolation"] == "artifact-paths-only"
        assert isinstance(a["reads"], list) and a["reads"]
        assert isinstance(a["writes"], list) and a["writes"]


def test_writes_stay_inside_artifact_tree():
    for a in forge.load_all():
        for w in a["writes"]:
            root = w.split("/")[0]
            assert root in forge.ARTIFACT_ROOTS, (
                f"{a['agent']} writes outside the artifact tree: {w}")


def test_only_scribe_may_request_gated_actions():
    for a in forge.load_all():
        if a["agent"] == "scribe":
            assert a["gate"]["external_actions"] == "gated"
        else:
            assert a["gate"]["external_actions"] == "denied"


def test_handoff_chain_each_stage_consumes_its_producer():
    """The wiring proof: consecutive stages share at least one artifact path,
    so no stage ever needs another agent's raw context (Rule 4)."""
    chain = forge.handoff_chain()
    assert len(chain) == 6
    for (producer, consumer) in zip(chain, chain[1:]):
        shared = set(producer["writes"]) & set(consumer["reads"])
        assert shared, f"{consumer['agent']} consumes nothing from {producer['agent']}"


def test_load_agent_single():
    warper = forge.load_agent("warper")
    assert warper["stage"] == 4
    assert any("runs/" in w for w in warper["writes"])


def test_load_agent_unknown_raises():
    with pytest.raises(forge.ForgeError):
        forge.load_agent("intern")


def test_yaml_files_exist_on_disk():
    d = forge.SUBAGENT_DIR
    expected = {"scout", "cartographer", "harness-builder",
                "warper", "reducer", "scribe"}
    on_disk = {p.stem for p in Path(d).glob("*.yaml")}
    assert expected <= on_disk


def test_build_handoff_prompt_names_only_paths():
    """What the orchestrator would inject: identity + artifact paths, nothing
    from the previous stage's raw context."""
    prompt = forge.build_handoff_prompt(
        "warper", artifacts=["missions/M-0001/manifest.json"])
    assert "warper" in prompt.lower()
    assert "missions/M-0001/manifest.json" in prompt
    assert "artifact" in prompt.lower()          # isolation instruction present
