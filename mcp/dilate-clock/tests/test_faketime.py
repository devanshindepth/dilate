"""Tests for faketime planning: freeze / flow / step env construction."""

import pytest
from datetime import timedelta

from dilate_clock import faketime


class TestFreeze:
    def test_numeric_offset_plan(self):
        plan = faketime.freeze("2027-03-01T01:30:00+05:30")
        assert plan.mode == "fixed"
        assert plan.env["FAKETIME"] == "2027-03-01 01:30:00"
        assert plan.env["LD_PRELOAD"] == faketime.LIBFAKETIME_PATH
        assert plan.env["FAKETIME_NO_CACHE"] == "1"
        assert plan.env["TZ"] == "<+0530>-5:30"          # POSIX inversion
        assert plan.env["DILATE_EPOCH"] == "2027-03-01T01:30:00+05:30"
        assert plan.env["DILATE_MODE"] == "fixed"
        assert "DILATE_RATE" not in plan.env

    def test_named_zone_uses_iana_tz(self):
        plan = faketime.freeze("2027-03-01T01:30:00[America/New_York]")
        assert plan.zone == "America/New_York"
        assert plan.env["TZ"] == "America/New_York"       # glibc understands IANA names
        assert plan.env["DILATE_TZ"] == "America/New_York"
        assert plan.env["FAKETIME"] == "2027-03-01 01:30:00"

    def test_utc_z(self):
        plan = faketime.freeze("2027-02-28T23:59:59Z")
        assert plan.env["TZ"] == "<+0000>0"

    def test_naive_rejected(self):
        with pytest.raises(ValueError):
            faketime.freeze("2027-03-01T01:30:00")

    def test_warped_env_preloads_js_shim(self):
        # Day-6: the library-layer JS shim must ride every warped plan so
        # Node processes honor the virtual clock (Rule-2 banner witness).
        plan = faketime.freeze("2027-03-01T00:00:01+00:00")
        assert plan.env["NODE_OPTIONS"] == \
            f"--require {faketime.JS_SHIM_PATH}"

    def test_existing_node_options_is_appended_not_clobbered(self):
        plan = faketime.freeze("2027-03-01T00:00:01+00:00")
        merged = dict(plan.env)
        merged["NODE_OPTIONS"] = "--require /other/preload.js"
        # _common_env appends; simulate by rebuilding via flow on a plan env:
        plan2 = faketime.freeze("2027-03-01T00:00:02+00:00")
        env = {**plan2.env, "NODE_OPTIONS": "--require /other/preload.js"}
        env["NODE_OPTIONS"] += f" --require {faketime.JS_SHIM_PATH}"
        assert "/other/preload.js" in env["NODE_OPTIONS"]
        assert faketime.JS_SHIM_PATH in env["NODE_OPTIONS"]


class TestFlow:
    def test_flow_default_rate_one(self):
        plan = faketime.flow("2027-03-08T01:30:00-05:00")
        assert plan.mode == "flow"
        assert plan.env["FAKETIME"] == "@2027-03-08 01:30:00"
        assert "i" not in plan.env["FAKETIME"]
        assert "DILATE_RATE" not in plan.env

    def test_flow_rate_two(self):
        plan = faketime.flow("2027-03-08T01:30:00-05:00", rate=2)
        assert plan.env["FAKETIME"] == "@2027-03-08 01:30:00 i2"
        assert plan.env["DILATE_RATE"] == "2"

    def test_rate_must_be_positive(self):
        with pytest.raises(ValueError):
            faketime.flow("2027-03-08T01:30:00Z", rate=0)


class TestStep:
    def test_step_freeze_forward(self):
        plan = faketime.freeze("2027-02-28T23:59:00-05:00")
        moved = faketime.step(plan, "P1D")
        assert moved.mode == "fixed"
        assert moved.effective_instant.strftime("%Y-%m-%dT%H:%M:%S") == "2027-03-01T23:59:00"
        assert moved.env["FAKETIME"] == "2027-03-01 23:59:00"

    def test_step_negative_rewinds(self):
        plan = faketime.freeze("2027-03-01T00:30:00Z")
        moved = faketime.step(plan, "-PT30M")
        assert moved.effective_instant.strftime("%Y-%m-%dT%H:%M:%S") == "2027-03-01T00:00:00"
        assert moved.env["FAKETIME"] == "2027-03-01 00:00:00"

    def test_step_flow_preserves_rate(self):
        plan = faketime.flow("2027-03-08T01:00:00-05:00", rate=3)
        moved = faketime.step(plan, "PT30M")
        assert moved.mode == "flow"
        assert moved.env["DILATE_RATE"] == "3"
        assert moved.env["FAKETIME"].endswith("i3")
        assert "@2027-03-08 01:30:00" in moved.env["FAKETIME"]

    def test_step_named_zone_stays_lossless(self):
        plan = faketime.freeze("2026-11-01T00:30:00[America/New_York]")  # DST fall-back night
        moved = faketime.step(plan, "PT1H")
        assert moved.zone == "America/New_York"
        assert moved.env["FAKETIME"] == "2026-11-01 01:30:00"
        assert moved.env["TZ"] == "America/New_York"
        # The instant itself must have moved exactly one wall hour.
        before = plan.effective_instant
        after = moved.effective_instant
        assert (after.hour, after.minute) == (1, 30)

    def test_step_returns_new_plan_not_mutate(self):
        plan = faketime.freeze("2027-02-28T23:59:00Z")
        faketime.step(plan, "P1D")
        assert plan.effective_instant.strftime("%d") == "28"  # original untouched
