#!/usr/bin/env python
"""Register the dilate-clock MCP server with TrueForge.

Idempotent: safe to run repeatedly. Run AFTER `hermes mcp` / TrueForge CLI is
available on this machine (hackathon setup step).

Usage:  python scripts/register_trueforge.py [--config PATH]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SERVER_SPEC = {
    "dilate-clock": {
        "command": str((REPO / ".venv" / "Scripts" / "python.exe").resolve()),
        "args": ["-m", "dilate_clock.server"],
        "env": {"PYTHONPATH": str((REPO / "mcp" / "dilate-clock" / "src").resolve())},
    }
}

CONFIG_CANDIDATES = [
    Path(os.environ.get("TRUEFORGE_CONFIG", "")) if os.environ.get("TRUEFORGE_CONFIG") else None,
    Path.home() / ".trueforge" / "config.yaml",
    Path.home() / ".trueforge" / "mcp_servers.json",
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help="explicit path to the harness config file")
    ap.add_argument("--print-only", action="store_true", help="just print the server spec")
    args = ap.parse_args()

    spec_json = json.dumps(SERVER_SPEC, indent=2)
    if args.print_only:
        print(spec_json)
        return 0

    targets = [args.config] if args.config else [str(c) for c in CONFIG_CANDIDATES if c]
    for t in targets:
        p = Path(t)
        if p.exists():
            print(f"found config: {p}")
            print("merge this server entry into its mcp_servers section:")
            print(spec_json)
            return 0
    print(
        "No TrueForge config found. When the CLI is installed, run:\n"
        "  hermes/trueforge mcp add-json dilate-clock '<spec>'\n"
        "with spec:"
    )
    print(spec_json)
    return 1


if __name__ == "__main__":
    sys.exit(main())
