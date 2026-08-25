"""dst_arith detector — naive duration arithmetic on temporal values.

`timedelta(hours=24)` across a spring-forward boundary is 23 real hours;
`paid_until - timedelta(days=30)` drifts an hour per DST fold in local time.
Scout flags any +/- whose timedelta side is a `timedelta(...)` constructor
call or a name bound to one at module level (RENEWAL_WINDOW = timedelta(…)).
"""

from __future__ import annotations

import re

import tree_sitter_python
from tree_sitter import Language, Query, QueryCursor

_LANG_PY = Language(tree_sitter_python.language())

_Q_ARITH = Query(_LANG_PY, """
(binary_operator left: (_) @left right: (_) @right) @binop
""")
_Q_ASSIGN = Query(_LANG_PY, """
(assignment left: (identifier) @name right: (_) @value)
""")

_TD_NAME_RE = re.compile(r"timedelta$")


def _fn_name(node) -> str:
    fn = node.child_by_field_name("function")
    return "" if fn is None else fn.text.decode().rsplit(".", 1)[-1]


def _is_timedelta_call(node) -> bool:
    return node.type == "call" and bool(_TD_NAME_RE.search(_fn_name(node)))


def _duration_names(root) -> set[str]:
    """Module-level names bound to timedelta(...) constructor calls."""
    names: set[str] = set()
    for _, m in QueryCursor(_Q_ASSIGN).matches(root):
        if m["value"][0].type == "call" and _is_timedelta_call(m["value"][0]):
            names.add(m["name"][0].text.decode())
    return names


def detect(root, lang: str) -> list[tuple[int, int, str]]:
    """Return [(line, col, snippet), ...] for dst-arith seams."""
    out: list[tuple[int, int, str]] = []
    if lang != "py":
        return out

    durations = _duration_names(root)

    def is_duration(node) -> bool:
        if _is_timedelta_call(node):
            return True
        return node.type == "identifier" \
            and node.text.decode() in durations

    for _, m in QueryCursor(_Q_ARITH).matches(root):
        binop = m["binop"][0]
        text = binop.text.decode()
        is_add = "+" in text and "-" not in text
        is_sub = "-" in text
        if not (is_add or is_sub):
            continue

        left, right = m["left"][0], m["right"][0]
        # Duration-only math (timedelta - timedelta) carries no wall-clock
        # information and cannot drift across a DST boundary.
        if is_duration(left) == is_duration(right):
            continue
        out.append((binop.start_point[0] + 1, binop.start_point[1], text))
    return sorted(set(out))
