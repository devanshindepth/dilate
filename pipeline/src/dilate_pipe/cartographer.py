"""Cartographer — the semantic stage that turns seams into hypotheses.

Day-5 upgrade of the walk-before-run thread: instead of hand-written
hypotheses, an LLM reads Scout's seam map and proposes warp hypotheses, which
are then held to the SAME deterministic contract the hand-written file always
passed (Rule 5: agent stages replace manual ones only behind the existing
artifact gates — Rule 1 is enforced downstream by the Warper regardless of
where a hypothesis came from).

Design notes
------------
* The LLM call is injected (`runner`) so the validation logic is testable
  without network access; `codex_runner` adapts the local codex CLI.
* Validation never trusts model output shape: unknown classes, dangling seam
  references, naive boundary instants, and duplicate ids are hard errors.
* The generated file lands at artifacts/hypotheses.gen.jsonl; promoting it to
  the pipeline input is an explicit operator step, keeping the hand-written
  fallback runnable at all times.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

from dilate_pipe import harness

ALLOWED_CLASSES = frozenset({
    "expiry", "dst_arith", "tz_naive", "calendar_math", "sched_drift",
})

REQUIRED_FIELDS = ("hyp_id", "seam_ids", "claim", "boundary_instants", "klass")

# The same instant grammar the Warper already executes: tz-aware ISO (+HH:MM
# offset) or named-zone bracket form used since day 4 ([America/New_York]).
_AWARE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}([+-]\d{2}:\d{2}|Z)$")
_ZONE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\[[A-Za-z0-9_+/ -]+\]$")

DEFAULT_SEAMS = "artifacts/seams.json"
DEFAULT_OUT = "artifacts/hypotheses.gen.jsonl"


class CartographerError(RuntimeError):
    pass


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def load_seams(path: str | Path) -> dict:
    """Load Scout's seams.json (either {schema, seams:[…]} or a bare list)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, list):
        data = {"seams": data}
    if not isinstance(data, dict) or not isinstance(data.get("seams"), list):
        raise CartographerError(f"{path}: expected {{'seams': [...]}}")
    return data


# ---------------------------------------------------------------------------
# Deterministic validation — every proposal must survive this, however it
# was produced.
# ---------------------------------------------------------------------------

def _instant_ok(inst: str) -> bool:
    if not isinstance(inst, str):
        return False
    if _ZONE_RE.match(inst):
        return True
    if not _AWARE_RE.match(inst):
        return False
    try:
        from datetime import datetime
        datetime.fromisoformat(inst.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def validate(hyps: list[dict], seams: dict) -> None:
    """Raise CartographerError unless hyps satisfy the artifact contract."""
    known_ids = {s.get("seam_id") for s in seams["seams"]}
    seen: set[str] = set()
    for h in hyps:
        where = f"hypothesis {h.get('hyp_id', '<no-id>')}"
        missing = [f for f in REQUIRED_FIELDS if f not in h]
        if missing:
            raise CartographerError(f"{where}: missing required field(s): {missing}")
        if h["hyp_id"] in seen:
            raise CartographerError(
                f"{where}: hyp_id values must be unique ('{h['hyp_id']}' repeats)")
        seen.add(h["hyp_id"])
        if h["klass"] not in ALLOWED_CLASSES:
            raise CartographerError(
                f"{where}: klass {h['klass']!r} not in {sorted(ALLOWED_CLASSES)}")
        dangling = [s for s in h["seam_ids"] if s not in known_ids]
        if dangling:
            raise CartographerError(
                f"{where}: references unknown seam(s) {sorted(dangling)}")
        insts = h["boundary_instants"]
        if not isinstance(insts, list) or len(insts) < 2:
            raise CartographerError(
                f"{where}: needs >= two boundary instants (baseline pair), "
                f"got {insts!r}")
        bad = [i for i in insts if not _instant_ok(i)]
        if bad:
            raise CartographerError(
                f"{where}: boundary instant(s) must be timezone-aware ISO or "
                f"[Zone] form, got {bad!r}")


def class_coverage(hyps: list[dict]) -> set[str]:
    """Distinct bug classes covered by a hypothesis set."""
    return {h.get("klass") for h in hyps if h.get("klass")} & ALLOWED_CLASSES


def _fixture_roots(seams: dict) -> set[str]:
    """Fixture repos present in the seam map: fixtures/<lang>-<name> roots."""
    roots = set()
    for s in seams["seams"]:
        parts = s.get("path", "").split("/")
        if len(parts) >= 2 and parts[0] == "fixtures":
            roots.add("/".join(parts[:2]))
    return roots


def coverage_ok(hyps: list[dict]) -> bool:
    """Task 21 bar: >= 80% of fixture classes hypothesized (4 of 5)."""
    return len(class_coverage(hyps)) / len(ALLOWED_CLASSES) >= 0.8


# ---------------------------------------------------------------------------
# Prompt + robust extraction of the model's answer
# ---------------------------------------------------------------------------

def build_prompt(seams_path: str | Path) -> str:
    seams = load_seams(seams_path)
    lines = [
        "You are the Cartographer stage of Dilate, a temporal QA pipeline.",
        "Below is the clock-seam map of a target repository produced by static",
        "analysis. Propose hypotheses about time-bomb behavior worth executing:",
        "",
    ]
    for s in seams["seams"]:
        lines.append(
            f"- {s['seam_id']} [{s['kind']}] {s['path']}:{s['line']} "
            f"in {s['symbol'] or '<module>'}: `{s['snippet']}`"
        )
    lines += [
        "",
        "Rules for each hypothesis object:",
        "- hyp_id: unique, matches ^HYP-[A-Za-z0-9._-]+$",
        "- seam_ids: non-empty subset of the seam ids above",
        "- claim: one precise sentence on how observable behavior diverges",
        "  across a calendar/clock boundary",
        "- boundary_instants: AT LEAST TWO timezone-aware instants to execute",
        "  at, either 'YYYY-MM-DDTHH:MM:SS+HH:MM' or",
        "  'YYYY-MM-DDTHH:MM:SS[America/New_York]' named-zone form",
        "- klass: exactly one of " + ", ".join(sorted(f'"{c}"' for c in ALLOWED_CLASSES)),
        "- priority: float 0..1 (blast radius)",
        "- fixture: the fixture repo this hypothesis targets (its driver runs",
        "  there): " + ", ".join(sorted(_fixture_roots(seams))),
        "- driver_hint: 'python driver.py' for py fixtures, 'node driver.js'",
        "  for js fixtures",
        "",
        'Output ONLY a JSON array of these objects, no prose.',
    ]
    return "\n".join(lines)


def extract_json_array(raw: str) -> list[dict]:
    """Pull the first JSON array out of an LLM reply (prose/fences welcome)."""
    fence = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", raw, re.DOTALL)
    candidates = [fence.group(1)] if fence else []
    start = raw.find("[")
    if start != -1:
        candidates.append(raw[start:])
    for cand in candidates:
        # Trim to the matching close bracket before parsing.
        depth = 0
        for end, ch in enumerate(cand):
            if ch == "[":
                depth += 1
            elif ch == "]":
                depth -= 1
                if depth == 0:
                    try:
                        arr = json.loads(cand[:end + 1])
                    except json.JSONDecodeError:
                        break
                    if isinstance(arr, list):
                        return arr
                    break
    raise CartographerError(
        f"no JSON array found in model output: {raw[:200]!r}")


def synthesize(seams_path: str | Path, out_path: str | Path,
               runner: Callable[[str], str] | None = None,
               require_full_coverage: bool = False) -> list[dict]:
    """seams.json -> (LLM proposals) -> validated hypotheses.jsonl on disk.

    One corrective retry: a malformed first attempt is fed back to the model
    verbatim ("your output was rejected because …") before giving up.
    Returns the parsed hypotheses; raises CartographerError WITHOUT writing
    the output file if every round fails validation (an invalid draft never
    becomes a pipeline-consumable artifact).
    """
    seams = load_seams(seams_path)
    prompt = build_prompt(seams_path)
    last_error: Exception | None = None
    for attempt in (1, 2):
        raw = (runner or codex_runner)(
            prompt if attempt == 1 else _retry_prompt(prompt, last_error))
        try:
            hyps = extract_json_array(raw)
            validate(hyps, seams)
            if not hyps:
                raise CartographerError("model proposed zero hypotheses")
        except CartographerError as e:
            last_error = e
            continue
        if require_full_coverage and not coverage_ok(hyps):
            raise CartographerError(
                f"class coverage too low: {sorted(class_coverage(hyps))}")
        out = Path(out_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            "".join(json.dumps(h) + "\n" for h in hyps), encoding="utf-8")
        return hyps
    raise CartographerError(
        f"model output rejected twice: {last_error}")


def _retry_prompt(original: str, error: Exception | None) -> str:
    why = f": {error}" if error else ""
    return (f"{original}\n\nYour previous output was rejected{why}. "
            "Return ONLY the corrected JSON array.")


# ---------------------------------------------------------------------------
# Local LLM runner: OpenAI Codex CLI, non-interactive
# ---------------------------------------------------------------------------

def codex_runner(prompt: str, timeout_s: int = 600) -> str:
    """Run `codex exec` with workspace read-only access; return stdout."""
    cmd = ["codex", "exec", "--sandbox", "read-only", "--skip-git-repo-check",
           "-", ]
    proc = subprocess.run(cmd, input=prompt, capture_output=True,
                          text=True, timeout=timeout_s,
                          shell=False, cwd=Path(__file__).resolve().parents[3])
    if proc.returncode != 0:
        raise CartographerError(
            f"codex exec failed ({proc.returncode}): {proc.stderr.strip()[:400]}")
    return proc.stdout


if __name__ == "__main__":
    repo = Path(__file__).resolve().parents[3]
    hyps = synthesize(repo / DEFAULT_SEAMS, repo / DEFAULT_OUT)
    print(f"cartographer: wrote {len(hyps)} hypotheses -> {DEFAULT_OUT}")
    print(f"coverage: {len(class_coverage(hyps))}/{len(ALLOWED_CLASSES)} classes")
    sys.exit(0)
