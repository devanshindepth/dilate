"""Task 21 — Cartographer: real LLM-generated hypotheses, deterministically gated.

The Cartographer turns Scout's seams.json into hypotheses.jsonl via an LLM.
Because an unsupervised LLM once could have hallucinated its way past Rule 1,
every artifact it produces must survive the same deterministic validation the
hand-written file always passed — and the swap must be provable (coverage
metric over the five classes, Rule 5 walk-before-run satisfied by keeping the
hand-written file runnable at any time).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from dilate_pipe import cartographer as cart  # noqa: E402
from dilate_pipe import harness  # noqa: E402

from pipe_helpers import REPO_ROOT, write_json  # noqa: E402

# Minimal seam map in exactly the shape scanner's emit_seams writes.
SEAMS = {
    "schema": "dilate.seams/1",
    "seams": [
        {"seam_id": "SEAM-py-0001", "kind": "tz_naive", "lang": "py",
         "path": "src/billing/renewal.py", "line": 8,
         "symbol": "stamp_order", "snippet": "datetime.now()"},
        {"seam_id": "SEAM-py-0002", "kind": "expiry", "lang": "py",
         "path": "src/billing/renewal.py", "line": 10,
         "symbol": "Subscription.is_active", "snippet": "paid_until > CUTOFF"},
        {"seam_id": "SEAM-py-0003", "kind": "dst_arith", "lang": "py",
         "path": "src/meetings.py", "line": 12,
         "symbol": "next_daily_meeting", "snippet": "utc + timedelta(days=1)"},
        {"seam_id": "SEAM-py-0004", "kind": "calendar_math", "lang": "py",
         "path": "src/invoice.py", "line": 20,
         "symbol": "next_invoice_date", "snippet": ".replace(month=...)"},
        {"seam_id": "SEAM-py-0005", "kind": "sched_drift", "lang": "py",
         "path": "src/jobs.py", "line": 4,
         "symbol": "SCHEDULE", "snippet": "'0 2 * * *'"},
    ],
}

VALID_HYP = {
    "hyp_id": "HYP-C001",
    "seam_ids": ["SEAM-py-0002"],
    "claim": "is_active flips exactly at the hardcoded cutoff wall time.",
    "boundary_instants": [
        "2027-02-28T23:59:59+00:00",
        "2027-03-01T00:00:01+00:00",
    ],
    "priority": 0.9,
    "klass": "expiry",
    "fixture": "fixtures/py-expiry",
    "driver_hint": "python driver.py",
}


@pytest.fixture()
def seams_path(tmp_path: Path) -> Path:
    return write_json(tmp_path / "seams.json", SEAMS)


def _hyp(**over) -> dict:
    return {**VALID_HYP, **over}


# ---------------------------------------------------------------------------
# Deterministic validation (the gate every LLM proposal must survive)
# ---------------------------------------------------------------------------

def test_validation_accepts_the_real_hand_written_file():
    """Contract pin: the production validator accepts the day-3/4 hand-written
    hypotheses verbatim — swapping in the Cartographer can't silently tighten
    or loosen the artifact contract."""
    hyps = harness.load_hypotheses(REPO_ROOT / "artifacts" / "hypotheses.jsonl")
    seams = cart.load_seams(REPO_ROOT / "artifacts" / "seams.json")
    cart.validate(hyps, seams)  # must not raise


def test_load_seams_accepts_bare_list_too(tmp_path: Path):
    p = tmp_path / "seams.json"
    p.write_text(json.dumps(SEAMS["seams"]), encoding="utf-8")
    assert len(cart.load_seams(p)["seams"]) == 5


@pytest.mark.parametrize("mut,why", [
    ({"hyp_id": "HYP-C001"}, "missing field"),          # drop nothing; dup id case below
])
def test_missing_required_field_rejected(seams_path, mut, why):
    bad = VALID_HYP.copy()
    del bad["claim"]
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([bad], cart.load_seams(seams_path))
    assert "claim" in str(e.value)


def test_unknown_class_rejected(seams_path):
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([_hyp(klass="off_by_one")], cart.load_seams(seams_path))
    assert "klass" in str(e.value)


def test_unknown_seam_reference_rejected(seams_path):
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([_hyp(seam_ids=["SEAM-py-9999"])],
                      cart.load_seams(seams_path))
    assert "SEAM-py-9999" in str(e.value)


def test_naive_boundary_instant_rejected(seams_path):
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([_hyp(boundary_instants=["2027-03-01T00:00:01",
                                               "2027-03-02T00:00:01+00:00"])],
                      cart.load_seams(seams_path))
    assert "timezone" in str(e.value).lower()


def test_named_zone_instant_accepted(seams_path):
    hyps = [_hyp(boundary_instants=[
        "2026-03-07T09:00:00[America/New_York]",
        "2026-03-08T09:00:00[America/New_York]",
    ])]
    cart.validate(hyps, cart.load_seams(seams_path))  # must not raise


def test_single_boundary_instant_rejected(seams_path):
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([_hyp(boundary_instants=["2027-03-01T00:00:01+00:00"])],
                      cart.load_seams(seams_path))
    assert "two" in str(e.value).lower()


def test_unparsable_instant_rejected(seams_path):
    with pytest.raises(cart.CartographerError):
        cart.validate([_hyp(boundary_instants=["not-a-date+00:00",
                                              "2027-03-01T00:00:01+00:00"])],
                      cart.load_seams(seams_path))


def test_duplicate_hyp_id_rejected(seams_path):
    with pytest.raises(cart.CartographerError) as e:
        cart.validate([VALID_HYP, VALID_HYP], cart.load_seams(seams_path))
    assert "unique" in str(e.value).lower()


# ---------------------------------------------------------------------------
# Coverage metric (proves the swap actually covers the five classes)
# ---------------------------------------------------------------------------

def test_class_coverage_counts_distinct_klasses(seams_path):
    hyps = [
        _hyp(),
        _hyp(hyp_id="HYP-C002", klass="dst_arith"),
        _hyp(hyp_id="HYP-C003", klass="dst_arith"),
    ]
    assert cart.class_coverage(hyps) == {"expiry", "dst_arith"}
    assert not cart.coverage_ok(hyps)
    all_five = [dict(_hyp(hyp_id=f"HYP-C{i:03d}", klass=k))
                for i, k in enumerate(
                    sorted(cart.ALLOWED_CLASSES), start=4)]
    assert cart.class_coverage(all_five) == cart.ALLOWED_CLASSES
    assert cart.coverage_ok(all_five)


# ---------------------------------------------------------------------------
# LLM plumbing: prompt building + robust extraction
# ---------------------------------------------------------------------------

def test_build_prompt_carries_seam_map_and_output_contract(seams_path):
    prompt = cart.build_prompt(seams_path)
    assert "SEAM-py-0002" in prompt                       # the actual seams
    assert '"expiry"' in prompt                           # allowed classes
    assert "JSON" in prompt and "[" in prompt             # array contract


def test_build_prompt_lists_fixture_roots_from_seam_map(tmp_path):
    seams = {
        "seams": [
            {"seam_id": "SEAM-js-0001", "kind": "expiry", "lang": "js",
             "path": "fixtures/js-expiry/src/billing/renewal.js", "line": 21,
             "symbol": "", "snippet": "new Date('2027-03-01')"},
            {"seam_id": "SEAM-py-0001", "kind": "tz_naive", "lang": "py",
             "path": "fixtures/py-expiry/src/billing/renewal.py", "line": 8,
             "symbol": "", "snippet": "datetime.now()"},
        ]
    }
    p = tmp_path / "seams.json"
    p.write_text(json.dumps(seams), encoding="utf-8")
    prompt = cart.build_prompt(p)
    assert "fixtures/js-expiry" in prompt
    assert "fixtures/py-expiry" in prompt
    assert "node driver.js" in prompt


def test_extract_json_array_plain():
    raw = json.dumps([VALID_HYP])
    assert cart.extract_json_array(raw)[0]["hyp_id"] == "HYP-C001"


def test_extract_json_array_from_prose_and_fence():
    raw = (
        "Here are my hypotheses:\n```json\n"
        + json.dumps([VALID_HYP], indent=2)
        + "\n```\nLet me know if you want more."
    )
    assert cart.extract_json_array(raw)[0]["klass"] == "expiry"


def test_extract_json_array_no_json_raises():
    with pytest.raises(cart.CartographerError):
        cart.extract_json_array("I could not find any time bombs, sorry.")


# ---------------------------------------------------------------------------
# synthesize(): runner-injected end-to-end
# ---------------------------------------------------------------------------

def test_synthesize_writes_validated_jsonl(seams_path, tmp_path: Path):
    out = tmp_path / "hypotheses.gen.jsonl"

    def fake_runner(prompt: str) -> str:
        assert "SEAM-py-0002" in prompt
        return "```json\n" + json.dumps([
            VALID_HYP,
            _hyp(hyp_id="HYP-C002", klass="dst_arith",
                 seam_ids=["SEAM-py-0003"],
                 boundary_instants=[
                     "2026-03-07T09:00:00[America/New_York]",
                     "2026-03-08T09:00:00[America/New_York]",
                 ]),
        ], indent=2) + "\n```"

    hyps = cart.synthesize(seams_path, out, runner=fake_runner)
    assert [h["hyp_id"] for h in hyps] == ["HYP-C001", "HYP-C002"]
    # Round-trip: what landed on disk is loadable by the EXISTING pipeline.
    loaded = harness.load_hypotheses(out)
    assert {h["klass"] for h in loaded} == {"expiry", "dst_arith"}


def test_synthesize_rejects_invalid_llm_output_without_writing(seams_path,
                                                               tmp_path: Path):
    out = tmp_path / "should-not-exist.jsonl"

    def bad_runner(prompt: str) -> str:
        return json.dumps([_hyp(boundary_instants=["2027-03-01T00:00:01"])])

    with pytest.raises(cart.CartographerError):
        cart.synthesize(seams_path, out, runner=bad_runner)
    assert not out.exists()  # invalid proposals never masquerade as artifacts


def test_synthesize_retries_once_with_feedback(seams_path, tmp_path: Path):
    """First attempt malformed -> the model gets ONE corrective round."""
    out = tmp_path / "after-retry.jsonl"
    calls: list[str] = []

    def flaky_runner(prompt: str) -> str:
        calls.append(prompt)
        if len(calls) == 1:
            return json.dumps([{"claim": "vague", "klass": "expiry"}])
        return json.dumps([VALID_HYP])

    hyps = cart.synthesize(seams_path, out, runner=flaky_runner)
    assert [h["hyp_id"] for h in hyps] == ["HYP-C001"]
    assert len(calls) == 2
    assert "rejected" in calls[1].lower()


def test_synthesize_gives_up_after_retry_budget(seams_path, tmp_path: Path):
    out = tmp_path / "never.jsonl"
    calls: list[str] = []

    def always_bad(prompt: str) -> str:
        calls.append(prompt)
        return "[]"

    with pytest.raises(cart.CartographerError):
        cart.synthesize(seams_path, out, runner=always_bad)
    assert len(calls) == 2
    assert not out.exists()
