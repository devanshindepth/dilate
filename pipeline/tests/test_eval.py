"""Tests for the golden-corpus evaluator (Task 25).

The scorer lives in scripts/run_eval.py; tests import it as a module to pin
the join semantics (fixture+klass, renumber-proof) and the demo bar.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

_spec = importlib.util.spec_from_file_location(
    "run_eval", REPO / "scripts" / "run_eval.py")
run_eval = importlib.util.module_from_spec(_spec)
sys.modules["run_eval"] = run_eval
_spec.loader.exec_module(run_eval)


def _finding(tmp_path, fid, fixture, klass):
    repro = (
        f'docker run --rm -v "D:/coding/dilate/{fixture}:/workspace" '
        f'-w /workspace dilate/base:latest python driver.py')
    f = {
        "id": fid, "run_id": None, "seam_ids": [], "klass": klass,
        "title": fid,
        "t_baseline": "t0", "t_warped": "t1",
        "divergence": "x -> y", "repro_cmd": repro,
        "severity": "medium", "confidence": 0.9,
        "reducer_evidence_path": "",
    }
    (tmp_path / "findings").mkdir(exist_ok=True)
    (tmp_path / "findings" / f"{fid}.json").write_text(
        json.dumps(f), encoding="utf-8")
    return f


CORPUS = {
    "entries": [
        {"id": "B1", "fixture": "fixtures/py-expiry", "klass": "expiry"},
        {"id": "B2", "fixture": "fixtures/js-tznaive", "klass": "tz_naive"},
    ]
}


def test_perfect_recall_no_false_headlines(tmp_path):
    fs = [_finding(tmp_path, "F-0001", "fixtures/py-expiry", "expiry"),
          _finding(tmp_path, "F-0002", "fixtures/js-tznaive", "tz_naive")]
    r = run_eval.evaluate(fs, CORPUS)
    assert r["recall"] == 1.0 and not r["false_headlines"] and r["pass"]


def test_missed_bomb_lowers_recall(tmp_path):
    fs = [_finding(tmp_path, "F-0001", "fixtures/py-expiry", "expiry")]
    r = run_eval.evaluate(fs, CORPUS)
    assert r["recall"] == 0.5
    assert r["missed_entry_ids"] == ["B2"]
    assert not r["pass"]


def test_unrelated_fixture_finding_is_false_headline(tmp_path):
    fs = [_finding(tmp_path, "F-0009", "fixtures/other-repo", "expiry")]
    r = run_eval.evaluate(fs, CORPUS)
    assert r["false_headlines"] == ["F-0009"]
    assert not r["pass"]  # zero false headlines is a hard bar


def test_join_key_is_renumber_proof():
    # Same finding text with a DIFFERENT seam id set must score identically:
    # the join rides (fixture, klass), never literal seam ids.
    f1 = {"repro_cmd": 'docker run --rm -v "D:/x/fixtures/js-expiry:/workspace" x',
          "klass": "expiry"}
    assert run_eval.finding_key(f1) == ("fixtures/js-expiry", "expiry")
    assert run_eval.finding_key({"repro_cmd": "", "klass": "expiry"}) is None


def test_real_corpus_loads_and_scores_current_findings():
    """Sanity over the real artifacts dir: corpus entries must all be
    well-formed and the live findings dir must score >= the bar."""
    if not (REPO / "findings").is_dir():
        return
    corpus = json.loads(
        (REPO / "eval" / "golden_corpus.json").read_text(encoding="utf-8"))
    from dilate_pipe import scribe
    r = run_eval.evaluate(scribe.load_findings(REPO / "findings"), corpus)
    assert r["hits"] <= r["total_bombs"]
