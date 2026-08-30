"""CLI for dilate-scan — the Scout's command-line face.

Usage:
    python -m dilate_scan <repo> [--json OUT] [--lang py,js] [--quiet]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from dilate_scan.repo import LANG_BY_SUFFIX, scan_repo, write_json

if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass


def _summary(seams, repo: str) -> str:
    lines = [f"Scout — {len(seams)} clock seams in {repo}"]
    counts = Counter(s.kind for s in seams)
    tally = " ".join(f"{kind}={n}" for kind, n in sorted(counts.items()))
    lines.append(f"  {tally}")
    if seams:
        lines.append("")
        width = max(len(s.path) for s in seams)
        for s in seams:
            loc = f"{s.path}:{s.line}"
            sym = f" in {s.symbol}" if s.symbol else ""
            lines.append(f"  {loc:<{width + 8}} {s.seam_id}  "
                         f"[{s.kind}] {s.snippet}{sym}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="dilate-scan",
        description="Extract clock seams (time-bomb candidates) from a repo.",
    )
    parser.add_argument("repo", help="path to the target repository")
    parser.add_argument("--json", dest="json_out", metavar="OUT",
                        help="also write the seams.json artifact to OUT")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress the human summary")
    args = parser.parse_args(argv)

    repo = Path(args.repo)
    if not repo.is_dir():
        print(f"error: repo path not found: {args.repo}", file=sys.stderr)
        return 2

    seams = scan_repo(repo)

    if args.json_out:
        write_json(args.json_out, repo)

    if not args.quiet:
        print(_summary(seams, args.repo))
    if args.json_out and not args.quiet:
        print(f"\nwrote {args.json_out}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
