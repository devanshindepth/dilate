"""Timeline primitives: tz-aware instants, wall-clock strings, POSIX TZ, ISO durations.

Pure logic only — no docker, no I/O. Everything here is exhaustively unit-tested.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


def parse_instant(value: str) -> datetime:
    """Parse an ISO-8601 instant. Refuses naive datetimes (Rule 2 in CONTEXT.md):
    a virtual clock position without a timezone is ambiguous and forbidden."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")) if value.endswith("Z") else datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError(
            f"instant must be timezone-aware (got {value!r}). "
            "Append 'Z', '+HH:MM', or an IANA zone suffix."
        )
    return dt


def wall_string(dt: datetime) -> str:
    """libfaketime's preferred absolute format: 'YYYY-MM-DD HH:MM:SS'.
    Interpreted by libfaketime in the container's LOCAL zone — callers must set
    TZ to match dt's zone (see posix_tz / iana_hint)."""
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def iso(dt: datetime) -> str:
    """Canonical round-trippable form used in ledger rows and findings."""
    return dt.isoformat()


def posix_tz(offset: timedelta) -> str:
    """Convert a UTC offset to a POSIX TZ string.

    POSIX TZ encodes 'time to ADD to local time to get UTC' — inverted versus
    ISO offsets. East zones take a minus value ('<+0530>-5:30'), west zones a
    bare positive number ('<-0800>8'), UTC is '<+0000>0'.
    """
    total_minutes = int(offset.total_seconds()) // 60
    hours, minutes = divmod(abs(total_minutes), 60)
    label = f"+{hours:02d}{minutes:02d}" if total_minutes >= 0 else f"-{hours:02d}{minutes:02d}"
    value_sign = "-" if total_minutes > 0 else ""
    if minutes:
        return f"<{label}>{value_sign}{hours}:{minutes:02d}"
    return f"<{label}>{value_sign}{hours}"


_TZ_NAME_RE = re.compile(r"(?P<base>.+?)(?:\[(?P<zone>[A-Za-z_]+/[A-Za-z_0-9+\-]+)\])?$")


def split_zone_suffix(value: str) -> tuple[str, str | None]:
    """Split an optional '[Area/City]' suffix off an instant string.

    Supports '2027-03-01T01:30:00[America/New_York]' — wall time in a named
    zone, which plain ISO cannot express unambiguously for DST-boundary math.
    Returns (instant_part_without_suffix, zone_or_None).
    """
    m = _TZ_NAME_RE.match(value.strip())
    if not m:
        raise ValueError(f"unparseable instant: {value!r}")
    return m.group("base"), m.group("zone")


def parse_instant_with_zone(value: str) -> tuple[datetime, str | None]:
    """Parse '2027-03-01T01:30:00+05:30[Asia/Kolkata]' → (aware_dt, 'Asia/Kolkata').

    When the bracketed zone is present, the base part is treated as WALL TIME
    in that zone (resolved via the stdlib zoneinfo database)."""
    base, zone = split_zone_suffix(value)
    if zone:
        from zoneinfo import ZoneInfo

        naive = datetime.fromisoformat(base)
        return naive.replace(tzinfo=ZoneInfo(zone)), zone
    return parse_instant(base), None


_DUR_RE = re.compile(
    r"^P(?:(?P<weeks>\d+)W)?(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?"
    r"(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def parse_duration(value: str) -> timedelta:
    """Parse a subset of ISO-8601 durations: PnW, PnD, PTnHnMnS and combos
    (e.g. 'P1DT6H', 'PT90M'). Zero components are fine; empty is not."""
    m = _DUR_RE.match(value)
    if not m or value in ("P", "PT"):
        raise ValueError(f"invalid ISO-8601 duration: {value!r}")
    g = {k: int(v) for k, v in m.groupdict(default="0").items()}
    return timedelta(
        weeks=g["weeks"],
        days=g["days"],
        hours=g["hours"],
        minutes=g["minutes"],
        seconds=g["seconds"],
    )


def advance(dt: datetime, duration: str | timedelta) -> datetime:
    """Move an instant forward (or backward for negative durations) by an
    ISO-8601 duration. Wall-clock arithmetic is INTENTIONAL here: stepping
    'one day' across a DST fold should land on the next wall-clock day, which
    is exactly the boundary behavior Dilate hunts for."""
    delta = duration if isinstance(duration, timedelta) else parse_duration(duration)
    return dt + delta
