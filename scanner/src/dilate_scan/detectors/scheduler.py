"""Scheduler-drift detector — cron strings and scheduler registrations.

A cron expression encodes local-time intent. When the environment's TZ differs
from the author's assumption (container default = UTC), jobs fire at the wrong
hour, double-fire across fall-back, or never fire across spring-forward.
Scout flags the literals mechanically:
  * 5-field cron expressions inside string literals ("0 3 * * *", "@daily")
  * cron()/CronTrigger(...) constructor calls with time-unit kwargs
  * dict/pair keys that name schedules ("crontab", "pattern", "schedule")
"""

from __future__ import annotations

import re

import tree_sitter_javascript
import tree_sitter_python
from tree_sitter import Language, Query, QueryCursor

_LANG_PY = Language(tree_sitter_python.language())
_LANG_JS = Language(tree_sitter_javascript.language())

_Q_STRINGS_PY = Query(_LANG_PY, "(string) @str")
_Q_CALLS_PY = Query(_LANG_PY, "(call function: (_) @fn) @call")
_Q_PAIRS_PY = Query(_LANG_PY, """
(pair key: (string) @key value: (string) @value)
""")
_Q_KWARGS_PY = Query(_LANG_PY, """
(keyword_argument name: (identifier) @name value: (_) @val)
""")

_Q_STRINGS_JS = Query(_LANG_JS, "(string) @str")
_Q_PAIRS_JS = Query(_LANG_JS, """
(pair key: (property_identifier) @key value: (string) @value)
""")
_Q_ARGS_JS = Query(_LANG_JS, """
(call_expression function: (identifier) @fn arguments: (arguments) @args)
""")

# 5-field cron: min hour dom month dow — each field a valid cron atom.
_CRON_RE = re.compile(
    r"^(?:(?:\*|\d+|\*/\d+|\d+-\d+|\d+(?:,\d+-?\d*)*)\s+){4}"
    r"(?:\*|\d+|\*/\d+|\d+-\d+|\d+(?:,\d+-?\d*)*)$"
)
_MACRO_RE = re.compile(r"^@(?:daily|hourly|weekly|monthly|yearly|midnight|reboot)$")
_SCHEDULE_KEYS = {"crontab", "cron", "schedule", "pattern", "interval"}
_TIME_UNIT_PARAMS = {
    "minute", "minute_on", "minutes", "hour", "hours", "day_of_week",
    "day", "day_of_month", "month", "week", "second",
}
_SCHEDULER_FNS = {"cron", "CronTrigger", "crontab", "schedule"}


def _is_cron_literal(s: str) -> bool:
    return _CRON_RE.match(s.strip()) is not None or _MACRO_RE.match(s.strip()) \
        is not None


def detect(root, lang: str) -> list[tuple[int, int, str]]:
    """Return [(line, col, snippet), ...] for every scheduler seam."""
    out: list[tuple[int, int, str]] = []
    seen: set[tuple[int, int]] = set()

    def add(node, snip: str):
        key = (node.start_point[0] + 1, node.start_point[1])
        if key not in seen:
            seen.add(key)
            out.append((*key, snip))

    def node_text(n) -> str:
        return n.text.decode()

    def unquote(n) -> str:
        return n.text.decode().strip("\"'") if n.type == "string" else ""

    if lang == "py":
        for _, m in QueryCursor(_Q_STRINGS_PY).matches(root):
            s = unquote(m["str"][0])
            if _is_cron_literal(s):
                node = m["str"][0]
                add(node, f'"{s}"')
        for _, m in QueryCursor(_Q_PAIRS_PY).matches(root):
            key, value = unquote(m["key"][0]), unquote(m["value"][0])
            if key.lower() in _SCHEDULE_KEYS and (
                _is_cron_literal(value) or key.lower() == "interval"
            ):
                node = m["value"][0]
                add(node, f'{key}: "{value}"')
        for _, m in QueryCursor(_Q_CALLS_PY).matches(root):
            fn_txt = node_text(m["fn"][0]).rsplit(".", 1)[-1]
            if fn_txt not in _SCHEDULER_FNS:
                continue
            call_node = m["call"][0]
            kw_hits = [
                node_text(kw["name"][0])
                for _, km in QueryCursor(_Q_KWARGS_PY).matches(call_node)
                for kw in [km]
                if node_text(kw["name"][0]) in _TIME_UNIT_PARAMS
                and kw["val"][0].type in ("string", "integer", "identifier")
            ]
            if kw_hits:
                add(call_node, f"{fn_txt}({','.join(sorted(set(kw_hits)))})")
    else:  # js
        for _, m in QueryCursor(_Q_STRINGS_JS).matches(root):
            s = unquote(m["str"][0])
            if _is_cron_literal(s):
                node = m["str"][0]
                add(node, f"'{s}'")
        for _, m in QueryCursor(_Q_PAIRS_JS).matches(root):
            key = m["key"][0].text.decode()
            value = unquote(m["value"][0])
            if key.lower() in _SCHEDULE_KEYS and _is_cron_literal(value):
                node = m["value"][0]
                add(node, f"{key}: '{value}'")
        for _, m in QueryCursor(_Q_ARGS_JS).matches(root):
            fn_txt = node_text(m["fn"][0]).rsplit(".", 1)[-1]
            args = m["args"][0]
            first = args.named_children[0] if args.named_children else None
            if fn_txt == "schedule" and first is not None and first.type == "string" \
                    and _is_cron_literal(unquote(first)):
                add(args, f"{fn_txt}('{unquote(first)}')")

    return sorted(out)
