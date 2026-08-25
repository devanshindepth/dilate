"""Scanner core — parses source files and extracts clock seams.

Mechanical stage of Dilate (the "Scout"). Parses Python and JavaScript with
tree-sitter and reports places where observable behavior depends on the wall
clock. No risk judgment happens here — hypotheses come later (Cartographer).

Repository-level walking and seams.json emission: dilate_scan.repo.
"""

from __future__ import annotations

from dataclasses import dataclass

from dilate_scan.detectors import calendar_math as _calendar_math
from dilate_scan.detectors import dst_arith as _dst_arith
from dilate_scan.detectors import expiry as _expiry
from dilate_scan.detectors import scheduler as _scheduler

import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Parser, Query, QueryCursor

LANG_BY_SUFFIX = {
    ".py": "py",
    ".js": "js",
    ".mjs": "js",
    ".cjs": "js",
}

_LANGS = {
    "py": Language(tree_sitter_python.language()),
    "js": Language(tree_sitter_javascript.language()),
}

_QUERIES: dict[str, dict[str, Query]] = {}


def _queries(lang: str) -> dict[str, Query]:
    """Compile (and cache) this language's seam-detection queries."""
    if lang in _QUERIES:
        return _QUERIES[lang]

    L = _LANGS[lang]
    built: dict[str, Query] = {}
    if lang == "py":
        # Any attribute call obj.method(...) — classified per-kind in Python.
        built["attr_call"] = Query(
            L,
            "(call function: (attribute object: (_) @obj"
            " attribute: (identifier) @method)) @call",
        )
    else:  # js — property is a property_identifier, not a field of call_expression
        built["member_call"] = Query(
            L,
            "(call_expression (member_expression object: (_) @obj"
            " (property_identifier) @method)) @call",
        )
        built["new_date"] = Query(
            L,
            "(new_expression constructor: (identifier) @ctor"
            " arguments: (arguments) @args)",
        )

    _QUERIES[lang] = built
    return _QUERIES[lang]


@dataclass(frozen=True)
class Seam:
    """One clock seam found by Scout."""

    seam_id: str
    kind: str          # expiry | dst_arith | tz_naive | calendar_math | sched_drift
    lang: str
    path: str
    line: int
    symbol: str
    snippet: str


@dataclass(frozen=True)
class _Raw:
    """A detected seam before IDs are assigned."""

    kind: str
    line: int
    symbol: str
    snippet: str
    col: int = 0


# Object names recognized as clock sources (Python modules/classes, JS globals).
_CLOCK_ROOTS = {"datetime", "date", "time", "arrow", "Date"}
_NOW_LIKE = {"now", "utcnow", "today", "gmtime", "localtime", "time", "ctime"}


def _symbol_for(root, node, lang: str) -> str:
    """Nearest enclosing def/class/function name ('' at module level)."""
    defs = (
        {"function_definition", "class_definition"}
        if lang == "py"
        else {"function_declaration", "method_definition", "class_declaration"}
    )
    cur = node.parent
    while cur is not None and cur is not root:
        if cur.type in defs:
            for child in cur.children:
                if child.type in ("identifier", "property_identifier"):
                    return child.text.decode()
        cur = cur.parent
    return ""


def _named_arg_count(call_node) -> int:
    """Number of real arguments in a call's argument list."""
    args = next((c for c in call_node.children if c.type == "argument_list"), None)
    if args is None:
        return 0
    return len(args.named_children)


def _detect_clock_calls(root, lang: str) -> list[_Raw]:
    """Wall-clock reads with no explicit timezone -> kind=tz_naive."""
    out: list[_Raw] = []
    queries = _queries(lang)

    if lang == "py":
        cursor = QueryCursor(queries["attr_call"])
        for _, m in cursor.matches(root):
            obj, meth, call = m["obj"][0], m["method"][0], m["call"][0]
            obj_t = obj.text.decode().rsplit(".", 1)[-1]
            meth_t = meth.text.decode()
            n_args = _named_arg_count(call)
            snip = None
            if meth_t == "astimezone" and n_args == 0:
                snip = ".astimezone()"
            elif meth_t == "local" and obj_t == "pendulum":
                snip = "pendulum.local"
            elif meth_t in _NOW_LIKE and obj_t in _CLOCK_ROOTS and n_args == 0:
                snip = f"{obj.text.decode()}.{meth_t}"
            if snip:
                out.append(_Raw("tz_naive", call.start_point[0] + 1,
                                _symbol_for(root, call, lang), snip,
                                call.start_point[1]))
    else:  # js
        for _, m in QueryCursor(queries["member_call"]).matches(root):
            obj, meth = m["obj"][0], m["method"][0]
            if obj.text.decode() == "Date" and meth.text.decode() == "now":
                out.append(_Raw("tz_naive", meth.start_point[0] + 1,
                                _symbol_for(root, meth, lang), "Date.now",
                                meth.start_point[1]))
        for _, m in QueryCursor(queries["new_date"]).matches(root):
            ctor, args = m["ctor"][0], m["args"][0]
            if ctor.text.decode() == "Date" and len(args.named_children) == 0:
                out.append(_Raw("tz_naive", ctor.start_point[0] + 1,
                                _symbol_for(root, ctor, lang), "new Date()",
                                ctor.start_point[1]))
    return out


def _node_at(root, line: int):
    """First node starting on `line` (1-based) — locates the enclosing symbol."""
    stack = [root]
    while stack:
        n = stack.pop(0)
        if n.start_point[0] + 1 == line:
            return n
        if n.start_point[0] + 1 <= line <= n.end_point[0] + 1:
            stack.extend(n.children)
    return root


def _wrap(locs: list[tuple[int, int, str]], kind: str, root,
          lang: str) -> list[_Raw]:
    """Convert (line, col, snippet) detector hits into _Raw seams."""
    return [
        _Raw(kind, line, _symbol_for(root, _node_at(root, line), lang), snip, col)
        for line, col, snip in locs
    ]


def scan_source(source: str, path: str) -> list[Seam]:
    """Parse one file's source and return its seams (in document order)."""
    suffix = "." + path.rsplit(".", 1)[-1].lower()
    lang = LANG_BY_SUFFIX.get(suffix)
    if lang is None:
        return []
    src = source.encode("utf-8")
    root = Parser(_LANGS[lang]).parse(src).root_node

    raws = [
        *_detect_clock_calls(root, lang),
        *_wrap(_expiry.detect(root, lang), "expiry", root, lang),
        *_wrap(_scheduler.detect(root, lang), "sched_drift", root, lang),
        *_wrap(_dst_arith.detect(root, lang), "dst_arith", root, lang),
        *_wrap(_calendar_math.detect(root, lang), "calendar_math", root, lang),
    ]
    raws.sort(key=lambda r: (r.line, r.col))

    return [
        Seam(
            seam_id=f"SEAM-{lang}-{i:04d}",
            kind=r.kind,
            lang=lang,
            path=path,
            line=r.line,
            symbol=r.symbol,
            snippet=r.snippet,
        )
        for i, r in enumerate(raws, start=1)
    ]
