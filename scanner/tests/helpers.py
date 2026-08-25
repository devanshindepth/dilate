"""Shared helpers for dilate-scan tests."""

from __future__ import annotations

import textwrap
from pathlib import Path

from dilate_scan import repo
from dilate_scan import scanner as _per_file

# Repo root, resolved from this file's location so tests pass from any cwd.
REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "fixtures"
PY_EXPIRY = str(FIXTURES / "py-expiry")


def scan_source(source: str, lang: str = "py") -> list:
    """Parse a source string and return its seams (sorted by line)."""
    return sorted(
        _per_file.scan_source(textwrap.dedent(source), f"test.{lang}"),
        key=lambda s: s.line,
    )


def kinds(seams) -> list[str]:
    return [s.kind for s in seams]


def snippets(seams) -> list[str]:
    return [s.snippet for s in seams]
