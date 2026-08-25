"""dst_arith and calendar_math seed detectors.

The remaining two classes from the plan's five-class table:
  * dst_arith      — naive duration arithmetic on clock values
  * calendar_math  — .replace(day=…) / .replace(month=…) landing on invalid dates

Scout seeds these statically; the Warper proves them across boundaries later.
"""

from helpers import kinds, scan_source


class TestDstArith:
    def test_timedelta_plus_naive_now(self):
        src = ("from datetime import datetime, timedelta\n"
               "later = datetime.now() + timedelta(hours=24)\n")
        seams = scan_source(src)
        assert any(s.kind == "dst_arith" and s.line == 2 for s in seams)

    def test_timedelta_bound_to_name(self):
        # RENEWAL_WINDOW = timedelta(days=30) … paid_until + RENEWAL_WINDOW
        src = ("from datetime import timedelta\n"
               "WINDOW = timedelta(days=30)\n"
               "later = paid_until + WINDOW\n")
        seams = scan_source(src)
        assert any(s.kind == "dst_arith" and s.line == 3 for s in seams)

    def test_date_minus_window(self):
        src = ("from datetime import date, timedelta\n"
               "start = paid_until - timedelta(days=30)\n")
        seams = scan_source(src)
        assert kinds(seams) == ["dst_arith"]

    def test_plain_addition_not_flagged(self):
        src = "total = price + tax\n"
        assert scan_source(src) == []

    def test_timedelta_construction_alone_not_flagged(self):
        src = "WINDOW = timedelta(days=30)\n"
        assert scan_source(src) == []


class TestCalendarMath:
    def test_replace_day(self):
        src = ("from datetime import date\n"
               "end = start.replace(day=31)\n")
        seams = scan_source(src)
        assert kinds(seams) == ["calendar_math"]
        assert seams[0].line == 2

    def test_replace_month_and_day(self):
        src = "x = d.replace(month=2, day=30)\n"
        seams = scan_source(src)
        assert len(seams) == 1
        assert "month=2" in seams[0].snippet or "day=30" in seams[0].snippet

    def test_replace_year_only_not_seam(self):
        # Year-only replace can't produce an invalid date.
        assert scan_source("y = d.replace(year=2027)\n") == []

    def test_replace_tzinfo_not_calendar_math(self):
        src = "z = dt.replace(tzinfo=timezone.utc)\n"
        assert [s for s in scan_source(src) if s.kind == "calendar_math"] == []
