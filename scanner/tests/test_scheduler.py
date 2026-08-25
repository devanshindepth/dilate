"""Task 8 — scheduler seams (sched_drift).

Cron expressions and scheduler registrations encode *local-time* intent; when
the container's TZ differs from the author's, jobs fire at the wrong hour or
never fire at all. Scout flags every schedule literal for later warping.
"""

from helpers import kinds, scan_source


class TestPythonSchedulers:
    def test_crontab_string(self):
        src = 'JOB = {"cmd": "backup", "crontab": "0 3 * * *"}\n'
        seams = scan_source(src)
        assert len(seams) == 1
        s = seams[0]
        assert s.kind == "sched_drift"
        assert "0 3 * * *" in s.snippet

    def test_cron_call(self):
        src = 'scheduler.add_job(run_report, cron(hour=3, minute=0))\n'
        assert kinds(scan_source(src)) == ["sched_drift"]

    def test_apscheduler_crontrigger_kwargs(self):
        src = "trigger = CronTrigger(day_of_week='mon', hour=2)\n"
        seams = scan_source(src)
        assert len(seams) == 1

    def test_schedule_dict_key(self):
        src = 'SCHEDULES = {"nightly": "@daily", "weekly": "0 4 * * 1"}\n'
        seams = scan_source(src)
        assert len(seams) == 2
        assert all(s.kind == "sched_drift" for s in seams)

    def test_prose_containing_cron_ignored(self):
        src = 'note = "0 3 * * * is not here"\nplain = "hello world"\n'
        # Exact-literal matching keeps precision: prose mentioning a pattern
        # is Cartographer's judgment call, not a mechanical seam.
        assert scan_source(src) == []

    def test_non_cron_string_ignored(self):
        src = 'name = "not a schedule"\nversion = "1.2.3"\n'
        assert scan_source(src) == []


class TestJsSchedulers:
    def test_node_cron_pattern(self):
        src = "cron.schedule('15 14 * * 1-5', runPayroll);\n"
        seams = scan_source(src, lang="js")
        assert len(seams) == 1
        assert seams[0].kind == "sched_drift"

    def test_node_schedule_key(self):
        src = "const cfg = { pattern: '0 0 * * *', tz: 'UTC' };\n"
        seams = scan_source(src, lang="js")
        assert any(s.kind == "sched_drift" for s in seams)
