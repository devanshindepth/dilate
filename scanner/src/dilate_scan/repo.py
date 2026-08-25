"""Repository walking, seam-ID assignment, and seams.json emission."""

from __future__ import annotations

import json
from pathlib import Path

from dilate_scan.scanner import LANG_BY_SUFFIX, Seam, _LANGS, _wrap, _Raw
from dilate_scan.scanner import _detect_clock_calls
from dilate_scan.detectors import calendar_math, dst_arith, expiry, scheduler

from tree_sitter import Parser

SKIP_DIRS = {
    ".git", ".hg", ".svn",          # VCS internals
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    "node_modules", ".venv", "venv", "env",
    "dist", "build", ".tox", ".eggs",
}


def _scan_file(abs_path: Path, rel_path: str) -> list[Seam]:
    suffix = abs_path.suffix.lower()
    lang = LANG_BY_SUFFIX.get(suffix)
    if lang is None:
        return []
    src = abs_path.read_bytes()
    root = Parser(_LANGS[lang]).parse(src).root_node

    raws = [
        *_detect_clock_calls(root, lang),
        *_wrap(expiry.detect(root, lang), "expiry", root, lang),
        *_wrap(scheduler.detect(root, lang), "sched_drift", root, lang),
        *_wrap(dst_arith.detect(root, lang), "dst_arith", root, lang),
        *_wrap(calendar_math.detect(root, lang), "calendar_math", root, lang),
    ]
    raws.sort(key=lambda r: (r.line, r.col))
    posix_rel = rel_path.replace("\\", "/")
    return [
        Seam(
            seam_id="",  # assigned after global sort below
            kind=r.kind,
            lang=lang,
            path=posix_rel,
            line=r.line,
            symbol=r.symbol,
            snippet=r.snippet,
        )
        for r in raws
    ]


def scan_repo(repo_path: str | Path) -> list[Seam]:
    """Walk a repository and return every seam, with stable IDs.

    IDs are assigned in (path, line) order so identical trees produce
    identical IDs across runs — the ledger's join key for re-runs.
    """
    repo = Path(repo_path)
    all_seams: list[Seam] = []
    for abs_path in sorted(repo.rglob("*")):
        if not abs_path.is_file():
            continue
        if any(part in SKIP_DIRS for part in abs_path.parts):
            continue
        rel = abs_path.relative_to(repo)
        all_seams.extend(_scan_file(abs_path, str(rel)))

    all_seams.sort(key=lambda s: (s.path, s.line, s.snippet))
    numbered = [
        Seam(
            seam_id=f"SEAM-{s.lang}-{i:04d}",
            kind=s.kind,
            lang=s.lang,
            path=s.path,
            line=s.line,
            symbol=s.symbol,
            snippet=s.snippet,
        )
        for i, s in enumerate(all_seams, start=1)
    ]
    return numbered


SCHEMA = "dilate.seams/1"


def write_json(out_path: str | Path, repo_path: str | Path) -> int:
    """Emit artifacts/seams.json; returns the number of seams written."""
    seams = scan_repo(repo_path)
    payload = {
        "schema": SCHEMA,
        "repo": str(repo_path),
        "seams": [
            {
                "seam_id": s.seam_id,
                "kind": s.kind,
                "lang": s.lang,
                "path": s.path,
                "line": s.line,
                "symbol": s.symbol,
                "snippet": s.snippet,
            }
            for s in seams
        ],
    }
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return len(seams)
