"""Task 6 — clock-call seams (tz_naive).

Scout must find every place code reads the wall clock without an explicit
timezone, plus the explicit-offset conversions that make tz handling wrong.
"""

from helpers import kinds, scan_source


class TestNowCalls:
    def test_datetime_now(self):
        seams = scan_source("import datetime\nx = datetime.datetime.now()\n")
        assert ("tz_naive", "datetime.datetime.now") in [(s.kind, s.snippet) for s in seams]

    def test_datetime_dot_now(self):
        seams = scan_source("from datetime import datetime\nx = datetime.now()\n")
        assert any(s.kind == "tz_naive" and s.snippet == "datetime.now" for s in seams)

    def test_utcnow(self):
        seams = scan_source("from datetime import datetime\nx = datetime.utcnow()\n")
        assert any(s.kind == "tz_naive" for s in seams)

    def test_date_today(self):
        seams = scan_source("from datetime import date\nx = date.today()\n")
        assert any(s.kind == "tz_naive" for s in seams)

    def test_time_time(self):
        seams = scan_source("import time\nx = time.time()\n")
        assert any(s.kind == "tz_naive" and s.snippet == "time.time" for s in seams)

    def test_fromtimestamp(self):
        seams = scan_source(
            "import calendar, time\ncalendar.timegm(time.gmtime())\nx = time.localtime()\n"
        )
        snips = [s.snippet for s in seams]
        assert "time.gmtime" in snips
        assert "time.localtime" in snips

    def test_arrow_now(self):
        seams = scan_source("import arrow\nx = arrow.now()\n")
        assert any(s.kind == "tz_naive" and s.snippet == "arrow.now" for s in seams)

    def test_pendulum_local(self):
        seams = scan_source("import pendulum\nx = pendulum.local(2027, 3, 1)\n")
        assert any(s.kind == "tz_naive" and s.snippet.endswith(".local") for s in seams)


class TestTzConversions:
    def test_astimezone_no_args_is_seam(self):
        seams = scan_source(
            "from datetime import datetime, timezone\n"
            "x = datetime.now(timezone.utc).astimezone()\n"
        )
        assert any(s.kind == "tz_naive" and s.snippet == ".astimezone()" for s in seams)

    def test_explicit_tz_arg_not_a_seam(self):
        seams = scan_source(
            "from datetime import datetime, timezone\nx = datetime.now(timezone.utc)\n"
        )
        assert not [s for s in seams if s.snippet == "datetime.now"]

    def test_replace_tzinfo_not_a_seam(self):
        seams = scan_source(
            "from datetime import datetime, timezone\n"
            "x = datetime.now().replace(tzinfo=timezone.utc)\n"
        )
        naive = [s for s in seams if s.snippet == "datetime.now"]
        assert len(naive) == 1
        assert not any(s.snippet.startswith(".replace") for s in seams)


class TestJsClock:
    def test_js_date_now(self):
        seams = scan_source("const t = Date.now();\n", lang="js")
        assert any(s.kind == "tz_naive" and s.snippet == "Date.now" for s in seams)

    def test_js_new_date_no_args(self):
        seams = scan_source("const d = new Date();\n", lang="js")
        assert any(s.kind == "tz_naive" for s in seams)
