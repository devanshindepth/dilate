"""calendar_math detector — .replace(day=…) / .replace(month=…) seams.

`d.replace(day=31)` detonates on Nov 31 (ValueError) or silently clamps in
hand-rolled reimplementations; `replace(month=2, day=30)` never exists.
Scout flags any replace() that touches day or month (year-only and tzinfo-only
replaces cannot produce invalid dates).
"""

from __future__ import annotations

import tree_sitter_python
from tree_sitter import Language, Query, QueryCursor

_LANG_PY = Language(tree_sitter_python.language())

_Q_REPLACE = Query(_LANG_PY, """
(call function: (attribute object: (_) @obj attribute: (identifier) @method)
      arguments: (argument_list) @args) @call
""")

_CALENDAR_KWARGS = {"day", "month"}


def detect(root, lang: str) -> list[tuple[int, int, str]]:
    """Return [(line, col, snippet), ...] for calendar-math seams."""
    out: list[tuple[int, int, str]] = []
    if lang != "py":
        return out

    for _, m in QueryCursor(_Q_REPLACE).matches(root):
        if m["method"][0].text.decode() != "replace":
            continue
        args_node = m["args"][0]
        kw_names = [
            c.child_by_field_name("name").text.decode()
            for c in args_node.named_children
            if c.type == "keyword_argument"
            and c.child_by_field_name("name") is not None
        ]
        cal = [k for k in kw_names if k in _CALENDAR_KWARGS]
        if cal:
            call_node = m["call"][0]
            obj_txt = m["obj"][0].text.decode()
            kw_txt = ",".join(
                c.text.decode() for c in args_node.named_children
                if c.type == "keyword_argument"
                and c.child_by_field_name("name") is not None
                and c.child_by_field_name("name").text.decode()
                in _CALENDAR_KWARGS
            )
            out.append((call_node.start_point[0] + 1, call_node.start_point[1],
                        f"{obj_txt}.replace({kw_txt})"))
    return sorted(set(out))
