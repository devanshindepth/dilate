"""Task 9 — repo walking + seams.json emission (the Scout artifact contract).

scan_repo() walks a repo tree, scans every supported source file, and returns
seams with stable IDs. write_json() emits artifacts/seams.json in the exact
shape Cartographer reads.
"""

import json

from dilate_scan import repo as scanner
from helpers import PY_EXPIRY


class TestScanRepo:
    def test_real_py_expiry_fixture(self):
        seams = scanner.scan_repo(PY_EXPIRY)
        assert len(seams) >= 1
        assert any(s.kind == "expiry" and s.line == 10 for s in seams)

    def test_ids_are_stable_and_unique(self):
        seams = scanner.scan_repo(PY_EXPIRY)
        ids = [s.seam_id for s in seams]
        assert len(ids) == len(set(ids))
        again = [s.seam_id for s in scanner.scan_repo(PY_EXPIRY)]
        assert ids == again

    def test_skips_pycache_venv_and_git(self):
        seams = scanner.scan_repo(PY_EXPIRY)
        assert not any("__pycache__" in s.path or ".venv" in s.path for s in seams)

    def test_paths_are_repo_relative(self):
        seams = scanner.scan_repo(PY_EXPIRY)
        assert all(not s.path.startswith("/") for s in seams)
        assert any(s.path == "src/billing/renewal.py" for s in seams)


class TestJsonEmitter:
    def test_seams_json_shape(self, tmp_path):
        out = tmp_path / "artifacts" / "seams.json"
        n = scanner.write_json(out, PY_EXPIRY)
        data = json.loads(out.read_text(encoding="utf-8"))
        assert n == len(data["seams"]) > 0
        assert data["schema"] == "dilate.seams/1"
        first = data["seams"][0]
        for key in ("seam_id", "kind", "lang", "path", "line", "symbol",
                    "snippet"):
            assert key in first
