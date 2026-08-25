"""Task 7 — expiry-literal seams.

Hardcoded calendar dates compared against the clock (or sitting in constants)
are the canonical time bombs: green all year, detonating at the boundary.
"""

from helpers import kinds, scan_source


class TestIsoStringCompares:
    def test_ge_compare_against_now(self):
        src = """
        from datetime import datetime
        if "2027-03-01" <= datetime.now().isoformat():
            shutdown()
        """
        seams = scan_source(src)
        assert any(
            s.kind == "expiry" and s.line == 3 and "2027-03-01" in s.snippet
            for s in seams
        )

    def test_le_compare_reversed(self):
        src = 'ok = datetime.now() < datetime.fromisoformat("2026-12-31T23:59:59")\n'
        seams = scan_source(src)
        assert kinds(seams) == ["tz_naive", "expiry"]

    def test_in_comparison_chain(self):
        src = 'assert start < datetime(2027, 1, 1) < end\n'
        seams = scan_source(src)
        assert kinds(seams) == ["expiry"]


class TestDatetimeLiterals:
    def test_datetime_constructor_literal(self):
        src = "CUTOFF = datetime(2027, 3, 1)\n"
        seams = scan_source(src)
        assert len(seams) == 1
        s = seams[0]
        assert (s.kind, s.symbol) == ("expiry", "")
        assert "datetime(2027, 3, 1)" in s.snippet

    def test_date_constructor_literal(self):
        src = "from datetime import date\nLAUNCH = date(2030, 12, 31)\n"
        seams = [s for s in scan_source(src) if s.kind == "expiry"]
        assert len(seams) == 1

    def test_fromisoformat_call(self):
        src = 'limit = datetime.fromisoformat("2028-06-30T00:00:00+00:00")\n'
        seams = scan_source(src)
        assert kinds(seams) == ["expiry"]
        assert "2028-06-30" in seams[0].snippet

    def test_strptime_format(self):
        src = 'end = datetime.strptime("2029/11/02", "%Y/%m/%d")\n'
        seams = scan_source(src)
        assert len(seams) == 1

    def test_year_2000_epoch_not_a_bomb(self):
        src = "EPOCH = datetime(1970, 1, 1)\nold = datetime(1999, 12, 31)\n"
        assert scan_source(src) == []

    def test_far_future_still_flagged(self):
        # Scout is mechanical; even 2999 dates are seams. Risk is judged later.
        assert len(scan_source("X = datetime(2999, 1, 1)\n")) == 1

    def test_small_numbers_not_dates(self):
        src = "rgb(255, 0, 64)\npoint(3, 4)\n"
        assert scan_source(src) == []


class TestJsExpiry:
    def test_js_iso_string_compare(self):
        src = "if (new Date('2031-01-01') < new Date()) { disable(); }\n"
        seams = scan_source(src, lang="js")
        assert kinds(seams) == ["expiry", "tz_naive"]

    def test_js_now_first(self):
        src = "if (Date.now() > new Date('2031-01-01')) { disable(); }\n"
        seams = scan_source(src, lang="js")
        assert kinds(seams) == ["tz_naive", "expiry"]

    def test_js_iso_via_const_concat(self):
        src = (
            'const CUTOFF = "2027-03-01";\n'
            'ok = new Date(CUTOFF + "T00:00:00Z") > new Date();\n'
        )
        seams = [s for s in scan_source(src, lang="js") if s.kind == "expiry"]
        assert len(seams) == 1
        assert "2027-03-01" in seams[0].snippet

    def test_js_compare_string_literal(self):
        src = 'if (new Date().toISOString() < "2030-06-30") { lock(); }\n'
        seams = [s for s in scan_source(src, lang="js") if s.kind == "expiry"]
        assert len(seams) == 1
        assert "2030-06-30" in seams[0].snippet

    def test_js_non_date_concat_not_flagged(self):
        src = 'const A = "abc"; x = new Date(A + "-tail");\n'
        seams = [s for s in scan_source(src, lang="js") if s.kind == "expiry"]
        assert seams == []
