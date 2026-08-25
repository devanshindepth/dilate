"""Task 9b — command-line entry point.

`python -m dilate_scan <repo>` prints a human summary;
`--json artifacts/seams.json` additionally writes the Scout artifact.
"""

import json

from dilate_scan import cli
from helpers import PY_EXPIRY


class TestCli:
    def test_summary_lists_seams(self, capsys):
        rc = cli.main([PY_EXPIRY])
        out = capsys.readouterr().out
        assert rc == 0
        assert "seam" in out.lower()
        assert "renewal.py" in out
        assert "expiry" in out

    def test_json_flag_writes_artifact(self, tmp_path, capsys):
        out_file = tmp_path / "seams.json"
        rc = cli.main([PY_EXPIRY, "--json", str(out_file)])
        assert rc == 0
        data = json.loads(out_file.read_text(encoding="utf-8"))
        assert data["schema"] == "dilate.seams/1"
        assert len(data["seams"]) > 0

    def test_missing_repo_is_error(self, capsys):
        rc = cli.main(["./no-such-repo-xyz"])
        err = capsys.readouterr().err
        assert rc == 2
        assert "not found" in err.lower() or "error" in err.lower()

    def test_kind_counts_in_summary(self, capsys):
        cli.main([PY_EXPIRY])
        out = capsys.readouterr().out
        # per-kind tally line, e.g. "tz_naive=4 expiry=1"
        assert "=" in out or ":" in out
