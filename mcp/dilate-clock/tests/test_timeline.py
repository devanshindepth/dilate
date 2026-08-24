"""Tests for timeline primitives."""

import pytest
from datetime import datetime, timedelta, timezone

from dilate_clock import timeline


class TestParseInstant:
    def test_accepts_offset(self):
        dt = timeline.parse_instant("2027-03-01T01:30:00+05:30")
        assert dt.utcoffset() == timedelta(hours=5, minutes=30)

    def test_accepts_z(self):
        dt = timeline.parse_instant("2027-03-01T01:30:00Z")
        assert dt.utcoffset() == timedelta(0)

    def test_rejects_naive(self):
        with pytest.raises(ValueError, match="timezone-aware"):
            timeline.parse_instant("2027-03-01T01:30:00")


class TestWallString:
    def test_format(self):
        dt = timeline.parse_instant("2027-02-28T23:59:59-05:00")
        assert timeline.wall_string(dt) == "2027-02-28 23:59:59"

    def test_iso_roundtrip(self):
        dt = timeline.parse_instant("2027-03-01T01:30:00+05:30")
        assert timeline.parse_instant(timeline.iso(dt)) == dt


class TestPosixTz:
    def test_positive_offset_inverts(self):
        assert timeline.posix_tz(timedelta(hours=5, minutes=30)) == "<+0530>-5:30"

    def test_negative_offset_inverts(self):
        assert timeline.posix_tz(timedelta(hours=-8)) == "<-0800>8"

    def test_utc(self):
        assert timeline.posix_tz(timedelta(0)) == "<+0000>0"


class TestZoneSuffix:
    def test_split_with_zone(self):
        base, zone = timeline.split_zone_suffix("2027-03-01T01:30:00[America/New_York]")
        assert base == "2027-03-01T01:30:00"
        assert zone == "America/New_York"

    def test_split_without_zone(self):
        base, zone = timeline.split_zone_suffix("2027-03-01T01:30:00+05:30")
        assert zone is None

    def test_zone_resolved_as_wall_time(self):
        dt, zone = timeline.parse_instant_with_zone("2027-03-01T01:30:00[Asia/Kolkata]")
        assert zone == "Asia/Kolkata"
        assert dt.utcoffset() == timedelta(hours=5, minutes=30)
        # Cross-check against an explicit offset for the same wall time.
        assert dt == datetime(2027, 3, 1, 1, 30, tzinfo=timezone(timedelta(hours=5, minutes=30)))


class TestDuration:
    @pytest.mark.parametrize(
        ("value", "expected"),
        [
            ("PT90M", timedelta(minutes=90)),
            ("P1D", timedelta(days=1)),
            ("P1DT6H", timedelta(days=1, hours=6)),
            ("PT1H30M", timedelta(hours=1, minutes=30)),
            ("P2W", timedelta(weeks=2)),
            ("PT0S", timedelta(0)),
        ],
    )
    def test_valid(self, value, expected):
        assert timeline.parse_duration(value) == expected

    @pytest.mark.parametrize("value", ["", "P", "PT", "P1X", "1D", "PD"])
    def test_invalid(self, value):
        with pytest.raises(ValueError, match="duration"):
            timeline.parse_duration(value)

    def test_advance(self):
        dt = timeline.parse_instant("2027-02-28T23:00:00Z")
        assert timeline.advance(dt, "PT1H") == datetime(2027, 3, 1, 0, 0, tzinfo=timezone.utc)
