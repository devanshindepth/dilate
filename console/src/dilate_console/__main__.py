"""`dilate-console` / `python -m dilate_console` — launch the control room.

Usage:
    dilate-console [--repo ROOT] [--host H] [--port P] [--no-browser]
                   [--allow-remote] [--access-log] [--version]

The console is loopback-only by default; --allow-remote is an explicit opt-in
because the UI can record approval-gate decisions.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .server import ConsoleServerError, Ctx, serve

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def build_ctx(repo_root: Path) -> Ctx:
    return Ctx(
        repo_root=repo_root,
        db_path=repo_root / "ledger" / "dilate.sqlite3",
        findings_dir=repo_root / "findings",
        artifacts_dir=repo_root / "artifacts",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dilate-console",
        description="Dilate control room — local GUI over the temporal ledger, "
                    "findings, and approval gate.",
    )
    parser.add_argument("--repo", default=".", type=Path,
                        help="repo root (default: cwd; must contain ledger/,"
                             " findings/, artifacts/)")
    parser.add_argument("--host", default="127.0.0.1",
                        help="bind host (default 127.0.0.1 — local only)")
    parser.add_argument("--port", default=8618, type=int,
                        help="port (default 8618)")
    parser.add_argument("--no-browser", action="store_true",
                        help="do not auto-open the browser")
    parser.add_argument("--allow-remote", action="store_true",
                        help="permit non-loopback bind addresses (the console "
                             "records gate decisions — think before using)")
    parser.add_argument("--access-log", action="store_true",
                        help="log every request to stderr")
    parser.add_argument("--version", action="version",
                        version=f"dilate-console {__version__}")
    args = parser.parse_args(argv)

    repo = args.repo.resolve()
    if not repo.is_dir():
        print(f"error: repo root not found: {repo}", file=sys.stderr)
        return 2

    ctx = build_ctx(repo)
    try:
        serve(ctx, host=args.host, port=args.port,
              open_browser=not args.no_browser,
              allow_remote=args.allow_remote, access_log=args.access_log)
    except ConsoleServerError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
