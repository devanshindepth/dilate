"""Golden-corpus evaluation (Task 25): recall@reported-findings + false headlines.

Ground truth: eval/golden_corpus.json — every seeded time bomb in fixtures/,
class-labeled. A headline finding HITS a corpus entry when the finding was
executed against the entry's fixture with the entry's class. The join key is
(fixture, klass) because literal seam IDs renumber whenever the scan root
changes (CONTEXT.md day-5 lesson); fixture and class ride every finding's own
repro command, so they are renumber-proof.

Findings hitting no corpus entry are FALSE HEADLINES (the other face of
Rule 1: executed divergence on non-bomb code is noise we count honestly).

Usage:
  ./.venv/Scripts/python.exe scripts/run_eval.py [--findings DIR] [--json OUT]

Prints 'EVAL-OK' when recall >= the demo bar (0.8) AND false headlines == 0.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_pipe import scribe  # noqa: E402

CORPUS_PATH = REPO_ROOT / "eval" / "golden_corpus.json"
DEFAULT_FINDINGS = REPO_ROOT / "findings"

# Day-6 demo bar from docs/PLAN.md §5.
RECALL_BAR = 0.8

_FIXTURE_RE = re.compile(r"-v \"[^\"]*/(fixtures/[A-Za-z0-9_-]+)[/:]")


def finding_key(finding: dict) -> tuple[str, str] | None:
    """(fixture_root, klass) for a finding, read off its own repro command."""
    m = _FIXTURE_RE.search(str(finding.get("repro_cmd", "")))
    if not m:
        return None
    return m.group(1), finding.get("klass", "")


def evaluate(findings: list[dict], corpus: dict) -> dict:
    entries = corpus["entries"]
    by_key: dict[tuple[str, str], list[str]] = {}
    for e in entries:
        by_key.setdefault((e["fixture"], e["klass"]), []).append(e["id"])

    hit_ids: set[str] = set()
    false_headlines = []
    for f in findings:
        key = finding_key(f)
        hits = by_key.get(key, []) if key else []
        if hits:
            hit_ids |= set(hits)
        else:
            false_headlines.append(f.get("id"))

    total = len(entries)
    recall = round(len(hit_ids) / total, 3) if total else 0.0
    return {
        "recall": recall,
        "hits": len(hit_ids),
        "total_bombs": total,
        "hit_entry_ids": sorted(hit_ids),
        "missed_entry_ids": sorted(e["id"] for e in entries
                                   if e["id"] not in hit_ids),
        "false_headlines": false_headlines,
        "findings_scored": len(findings),
        "recall_bar": RECALL_BAR,
        "pass": (len(hit_ids) / total >= RECALL_BAR if total else False)
                and not false_headlines,
    }


def main(argv: list[str]) -> int:
    findings_dir = DEFAULT_FINDINGS
    out_json = None
    args = list(argv)
    while args:
        a = args.pop(0)
        if a == "--findings":
            findings_dir = Path(args.pop(0))
        elif a == "--json":
            out_json = Path(args.pop(0))

    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    findings = scribe.load_findings(findings_dir)
    result = evaluate(findings, corpus)

    print(json.dumps(result, indent=2))
    if out_json:
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(result, indent=2), encoding="utf-8")

    print(f"recall@reported = {result['hits']}/{result['total_bombs']} "
          f"= {result['recall']:.0%} (bar {RECALL_BAR:.0%}), "
          f"false headlines = {len(result['false_headlines'])}")
    print("EVAL-" + ("OK" if result["pass"] else "BROKEN"))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
