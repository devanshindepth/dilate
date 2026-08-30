#!/usr/bin/env python3
"""Unified runner for the full Dilate temporal QA pipeline.

Usage:
  python scripts/run_pipeline.py [--scan] [--clean-state] [--repo PATH]
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "pipeline" / "src"))

from dilate_pipe.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
