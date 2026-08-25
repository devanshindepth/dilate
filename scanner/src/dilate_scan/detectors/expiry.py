"""Expiry-literal detector — hardcoded calendar dates that can time out.

Flags:
  * datetime()/date() constructor literals with plausible Y/M/D integers
  * datetime.fromisoformat(<iso>) / datetime.strptime(<iso>, <%Y...>)
  * ISO-8601 date string literals appearing inside comparisons
Anything before 2000 is treated as epoch/anchor noise, not a bomb.

Candidates found inside an already-flagged span (e.g. the ISO string feeding
fromisoformat) are dropped, so one literal yields exactly one seam.
"""

from __future__ import annotations

import re

import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Query, QueryCursor

_LANG_PY = Language(tree_sitter_python.language())
_LANG_JS = Language(tree_sitter_javascript.language())

_MIN_YEAR = 2000

_Q_ATTR_CALL = Query(_LANG_PY, """
(call function: (attribute object: (_) @obj attribute: (identifier) @method)
      arguments: (argument_list) @args) @call
""")
_Q_PLAIN_CALL = Query(_LANG_PY, """
(call function: (identifier) @fn arguments: (argument_list) @args) @call
""")
_Q_COMPARE_STR = Query(_LANG_PY, """
(comparison_operator (string) @str)
""")
_Q_NEW_DATE = Query(_LANG_JS, """
(new_expression constructor: (identifier) @ctor arguments: (arguments) @args)
""")
_Q_COMPARE_STR_JS = Query(_LANG_JS, """
(binary_expression (string) @str)
""")
# Module-level JS bindings whose initializer is a bare string literal
# (`const CUTOFF = "2027-03-01";`) — resolved so call sites like
# `new Date(CUTOFF + 'T00:00:00Z')` are recognized as expiry bombs.
_Q_LEXICAL_JS = Query(_LANG_JS, """
(variable_declarator name: (identifier) @name value: (string) @val)
""")

_ISO_RE = re.compile(r"\b([2-9]\d{3})-(\d{2})-(\d{2})")
# datetime(2027, 3, 1[, ...]) — Y, M, D first; trailing args (h, m, s) allowed.
_YMD_RE = re.compile(r"^([2-9]\d{3}),\s*(\d{1,2}),\s*(\d{1,2})(?:,|$)")
_STRPTIME_FMT_RE = re.compile(r"%Y")


def _plausible_ymd(year: int, month: int, day: int) -> bool:
    return year >= _MIN_YEAR and 1 <= month <= 12 and 1 <= day <= 31


def _js_string_consts(root) -> dict[str, str]:
    """Module-level `const NAME = "literal";` string bindings (JS)."""
    consts: dict[str, str] = {}
    for _, m in QueryCursor(_Q_LEXICAL_JS).matches(root):
        raw = m["val"][0].text.decode().strip("\"'")
        if _ISO_RE.match(raw):
            consts[m["name"][0].text.decode()] = raw
    return consts


def detect(root, lang: str) -> list[tuple[int, int, str]]:
    """Public entry: [(line, col, snippet), ...] for every expiry literal."""
    return _detect_expiry(root, lang)


def _detect_expiry(root, lang: str) -> list[tuple[int, int, str]]:
    """Return [(line, snippet), ...] for every expiry-literal seam."""
    candidates: list[tuple[int, int, int, str]] = []  # (start, end, line, snip)

    if lang == "py":
        for _, m in QueryCursor(_Q_ATTR_CALL).matches(root):
            obj_full = m["obj"][0].text.decode()
            root_name = obj_full.rsplit(".", 1)[-1]
            meth = m["method"][0].text.decode()
            args_node = m["args"][0]
            call_node = m["call"][0]
            inner = args_node.text.decode().strip().strip("()")

            ymd = _YMD_RE.match(inner.replace(" ", ""))
            if root_name in ("datetime", "date") and meth == root_name and ymd \
                    and _plausible_ymd(*map(int, ymd.groups())):
                candidates.append((call_node.start_byte, call_node.end_byte,
                                   call_node.start_point[0] + 1,
                                   call_node.start_point[1],
                                   f"{obj_full}.{meth}({inner})"))
            elif root_name == "datetime" and meth == "fromisoformat" \
                    and _ISO_RE.search(inner):
                iso_literal = _ISO_RE.search(inner).group(0)
                candidates.append((call_node.start_byte, call_node.end_byte,
                                   call_node.start_point[0] + 1,
                                   call_node.start_point[1],
                                   f"{obj_full}.fromisoformat('{iso_literal}')"))
            elif meth == "strptime" and _STRPTIME_FMT_RE.search(inner):
                candidates.append((call_node.start_byte, call_node.end_byte,
                                   call_node.start_point[0] + 1,
                                   call_node.start_point[1],
                                   f"{obj_full}.strptime({inner})"))

        for _, m in QueryCursor(_Q_PLAIN_CALL).matches(root):
            fn = m["fn"][0].text.decode()
            args_node = m["args"][0]
            call_node = m["call"][0]
            inner = args_node.text.decode().strip().strip("()")
            ymd = _YMD_RE.match(inner.replace(" ", ""))
            if fn in ("datetime", "date") and ymd \
                    and _plausible_ymd(*map(int, ymd.groups())):
                candidates.append((call_node.start_byte, call_node.end_byte,
                                   call_node.start_point[0] + 1,
                                   call_node.start_point[1],
                                   f"{fn}({inner})"))

        for _, m in QueryCursor(_Q_COMPARE_STR).matches(root):
            str_node = m["str"][0]
            raw = str_node.text.decode().strip("\"'")
            mt = _ISO_RE.match(raw)
            if mt and _plausible_ymd(int(mt.group(1)), int(mt.group(2)),
                                     int(mt.group(3))):
                candidates.append((str_node.start_byte, str_node.end_byte,
                                   str_node.start_point[0] + 1,
                                   str_node.start_point[1], raw))
    else:  # js
        for _, m in QueryCursor(_Q_NEW_DATE).matches(root):
            ctor = m["ctor"][0].text.decode()
            args_node = m["args"][0]
            if ctor != "Date" or len(args_node.named_children) == 0:
                continue
            first = args_node.named_children[0]
            raw = first.text.decode().strip("\"'")
            mt = _ISO_RE.match(raw)
            if first.type == "string":
                if mt and _plausible_ymd(int(mt.group(1)), int(mt.group(2)),
                                         int(mt.group(3))):
                    candidates.append((first.start_byte, first.end_byte,
                                       first.start_point[0] + 1,
                                       first.start_point[1],
                                       f"new Date('{raw}')"))
            elif first.type == "binary_expression":
                # new Date(CUTOFF + 'T00:00:00Z') — an ISO literal flowing in
                # via concatenation (directly or through a const) is still a
                # hardcoded calendar bomb. Substitute known string consts
                # before scanning for the date literal.
                inner = args_node.text.decode().strip("()")
                for name, lit in _js_string_consts(root).items():
                    inner = re.sub(rf"\b{re.escape(name)}\b", f'"{lit}"', inner)
                mt2 = _ISO_RE.search(inner)
                if mt2 and _plausible_ymd(int(mt2.group(1)), int(mt2.group(2)),
                                          int(mt2.group(3))):
                    candidates.append((first.start_byte, first.end_byte,
                                       first.start_point[0] + 1,
                                       first.start_point[1],
                                       f"new Date({inner})"))

        # ISO date literals inside JS comparisons (incl. ===/!== chains).
        for _, m in QueryCursor(_Q_COMPARE_STR_JS).matches(root):
            str_node = m["str"][0]
            raw = str_node.text.decode().strip("\"'")
            mt = _ISO_RE.match(raw)
            if mt and _plausible_ymd(int(mt.group(1)), int(mt.group(2)),
                                     int(mt.group(3))):
                candidates.append((str_node.start_byte, str_node.end_byte,
                                   str_node.start_point[0] + 1,
                                   str_node.start_point[1], raw))

    # Drop candidates nested inside an already-flagged span (keeps one seam
    # per literal even when a comparison wraps a fromisoformat call).
    kept: list[tuple[int, int, int, int, str]] = []
    for cand in sorted(candidates, key=lambda c: (c[1] - c[0]), reverse=True):
        if not any(s <= cand[0] and cand[1] <= e for s, e, *_ in kept):
            kept.append(cand)

    return sorted((line, col, snip) for _, _, line, col, snip in kept)
