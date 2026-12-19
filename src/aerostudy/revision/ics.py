"""Local UTF-8 iCalendar subset. Reject unsupported timing instead of losing conflicts."""

import re
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from aerostudy.revision.slots import Interval


def _instant(field: str, local: tzinfo, zones: Mapping[str, tzinfo]) -> tuple[datetime, bool]:
    head, _, value = field.partition(":")
    params: dict[str, str] = {}
    for item in head.split(";")[1:]:
        key, sep, arg = item.partition("=")
        if not sep or key.upper() not in ("TZID", "VALUE"):
            raise ValueError("Unsupported date parameter")
        params[key.upper()] = arg.strip('"')
    day = params.get("VALUE", "DATE-TIME").upper() == "DATE"
    if not re.fullmatch(r"[0-9]{8}" if day else r"[0-9]{8}T[0-9]{6}Z?", value):
        raise ValueError("Invalid calendar date")
    zone = UTC if value.endswith("Z") else local
    if name := params.get("TZID"):
        if day or value.endswith("Z"):
            raise ValueError("Conflicting timezone")
        try:
            zone = zones.get(name) or ZoneInfo(name)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown timezone") from exc
    stamp = datetime.strptime(value.rstrip("Z"), "%Y%m%d" if day else "%Y%m%dT%H%M%S")
    aware = stamp.replace(tzinfo=zone)
    if aware.utcoffset() != aware.replace(fold=1).utcoffset():
        raise ValueError("Ambiguous or nonexistent local time")
    return aware, day


def _event(fields: dict[str, str], local: tzinfo, zones: Mapping[str, tzinfo]) -> Interval | None:
    if (
        fields.get("STATUS", "").upper() == "STATUS:CANCELLED"
        or fields.get("TRANSP", "").upper() == "TRANSP:TRANSPARENT"
    ):
        return None
    if fields.keys() & {"RRULE", "EXRULE", "RDATE", "EXDATE", "RECURRENCE-ID", "DURATION"}:
        raise ValueError("Expand recurring events and supply explicit end times first")
    start, day = _instant(fields.get("DTSTART", ""), local, zones)
    if day and "DTEND" not in fields:
        return Interval(start, start + timedelta(days=1))
    end, end_day = _instant(fields.get("DTEND", ""), local, zones)
    if day != end_day:
        raise ValueError("Mixed date types")
    return Interval(start, end)


def busy_intervals(
    data: bytes, *, local: tzinfo, zones: Mapping[str, tzinfo] | None = None
) -> tuple[Interval, ...]:
    """Extract occupied VEVENT intervals only. Never follow URLs or retain descriptions."""
    if len(data) > 5_000_000:
        raise ValueError("Calendar too large")
    lines = re.sub(rb"\r?\n[ \t]", b"", data).decode("utf-8-sig").splitlines()
    if not lines or lines[0].upper() != "BEGIN:VCALENDAR" or lines[-1].upper() != "END:VCALENDAR":
        raise ValueError("Expected one calendar")
    stack: list[str] = []
    fields: dict[str, str] = {}
    result: list[Interval] = []
    for line in lines[1:-1]:
        head, sep, value = line.partition(":")
        if not sep:
            raise ValueError("Malformed calendar property")
        key = head.split(";")[0].upper()
        if key == "BEGIN":
            component = value.upper()
            if component == "VCALENDAR" or (component == "VEVENT" and stack):
                raise ValueError("Nested calendar or event")
            stack.append(component)
        elif key == "END":
            if not stack or stack.pop() != value.upper():
                raise ValueError("Unbalanced calendar component")
            if value.upper() == "VEVENT":
                interval = _event(fields, local, zones or {})
                if interval:
                    result.append(interval)
                fields = {}
        elif stack == ["VEVENT"] and key in {
            "DTSTART",
            "DTEND",
            "RRULE",
            "EXRULE",
            "RDATE",
            "EXDATE",
            "RECURRENCE-ID",
            "DURATION",
            "TRANSP",
            "STATUS",
        }:
            if key in fields:
                raise ValueError("Duplicate event property")
            fields[key] = line
    if stack:
        raise ValueError("Unclosed component")
    return tuple(sorted(result))
