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
    if params.get("VALUE", "DATE-TIME").upper() not in ("DATE", "DATE-TIME"):
        raise ValueError("Invalid calendar type")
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


MAX_EVENTS = 4096
MAX_DAYS = 3660
WEEK = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")


def _checked(stamp: datetime) -> datetime:
    if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
        raise ValueError("Invalid local occurrence")
    return stamp


def _starts(start: datetime, day: bool, rule: str, budget: int) -> list[datetime]:
    if budget < 1:
        raise ValueError("Too many occurrences")
    if not rule:
        return [start]
    parts: dict[str, str] = {}
    for pair in rule.upper().split(";"):
        key, sep, value = pair.partition("=")
        if (
            not sep
            or not value
            or key in parts
            or key not in {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY"}
        ):
            raise ValueError("Unsupported recurrence field")
        parts[key] = value
    freq = parts.get("FREQ")
    if freq not in ("DAILY", "WEEKLY") or ("COUNT" in parts) == ("UNTIL" in parts):
        raise ValueError("Expected bounded daily or weekly recurrence")
    count = int(parts.get("COUNT", str(budget)))
    step = int(parts.get("INTERVAL", "1"))
    if not 1 <= count <= budget or not 1 <= step <= MAX_DAYS:
        raise ValueError("Recurrence limit exceeded")
    until = None
    if "UNTIL" in parts:
        field = "UNTIL;VALUE=DATE:" if day else "UNTIL:"
        until, _ = _instant(field + parts["UNTIL"], start.tzinfo or UTC, {})
        if until < start or until - start > timedelta(days=MAX_DAYS):
            raise ValueError("Unsupported recurrence horizon")
    default = WEEK[start.weekday()] if freq == "WEEKLY" else ",".join(WEEK)
    days = {WEEK.index(k) for k in parts.get("BYDAY", default).split(",")}
    if start.weekday() not in days:
        raise ValueError("DTSTART must match BYDAY")
    result: list[datetime] = []
    for offset in range(MAX_DAYS + 1):
        block = offset if freq == "DAILY" else (start.weekday() + offset) // 7
        if block % step or (start.weekday() + offset) % 7 not in days:
            continue
        stamp = start + timedelta(days=offset)
        if until is not None and stamp > until:
            return result
        if len(result) >= budget:
            raise ValueError("Too many occurrences")
        result.append(_checked(stamp))
        if until is None and len(result) == count:
            return result
    if until is None:
        raise ValueError("Recurrence horizon exceeded")
    return result


def _event(
    fields: dict[str, str], local: tzinfo, zones: Mapping[str, tzinfo], budget: int
) -> list[Interval]:
    if fields.keys() & {"EXRULE", "RDATE", "RECURRENCE-ID"}:
        raise ValueError("Unsupported recurrence exception")
    if (
        fields.get("STATUS", "").upper() == "STATUS:CANCELLED"
        or fields.get("TRANSP", "").upper() == "TRANSP:TRANSPARENT"
    ):
        return []
    start, day = _instant(fields.get("DTSTART", ""), local, zones)
    days = 0
    elapsed = timedelta()
    if "DURATION" in fields:
        duration = fields["DURATION"].partition(":")[2].upper().removeprefix("+")
        match = re.fullmatch(
            r"P(?:(\d+)W|(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?)", duration
        )
        if not match or "DTEND" in fields or duration.endswith("T") or (day and "T" in duration):
            raise ValueError("Invalid event duration")
        weeks, d, h, m, s = (int(v or 0) for v in match.groups())
        days = 7 * weeks + d
        elapsed = timedelta(hours=h, minutes=m, seconds=s)
    elif day and "DTEND" not in fields:
        days = 1
    else:
        end, end_day = _instant(fields.get("DTEND", ""), local, zones)
        if day != end_day:
            raise ValueError("Mixed date types")
        if day:
            days = (end.date() - start.date()).days
        else:
            elapsed = end.astimezone(UTC) - start.astimezone(UTC)
    excluded: set[datetime] = set()
    for line in fields.get("EXDATE", "").splitlines():
        head, _, values = line.partition(":")
        for value in values.split(","):
            stamp, is_day = _instant(head + ":" + value, local, zones)
            if is_day != day:
                raise ValueError("Mismatched EXDATE")
            excluded.add(stamp.astimezone(UTC))
    starts = _starts(start, day, fields.get("RRULE", "").partition(":")[2], budget)
    return [
        Interval(t, _checked(t + timedelta(days=days)).astimezone(UTC) + elapsed)
        for t in starts
        if t.astimezone(UTC) not in excluded
    ]


def busy_intervals(
    data: bytes, *, local: tzinfo, zones: Mapping[str, tzinfo] | None = None
) -> tuple[Interval, ...]:
    """Extract occupied VEVENT intervals only. Never follow URLs or retain descriptions."""
    if len(data) > 5_000_000:
        raise ValueError("Calendar too large")
    lines = re.sub(rb"\r?\n[ \t]", b"", data).decode("utf-8-sig").splitlines()
    if not lines or lines[0].upper() != "BEGIN:VCALENDAR" or lines[-1].upper() != "END:VCALENDAR":
        raise ValueError("Expected one calendar")
    if len(lines) > 100_000:
        raise ValueError("Too many calendar properties")
    events = 0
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
                events += 1
                if events > MAX_EVENTS:
                    raise ValueError("Too many events")
                try:
                    result.extend(
                        _event(
                            fields,
                            local,
                            zones if zones is not None else {},
                            MAX_EVENTS - len(result),
                        )
                    )
                except OverflowError as exc:
                    raise ValueError("Calendar date out of range") from exc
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
            if key == "EXDATE" and key in fields:
                if len(fields[key]) + len(line) > 100_000:
                    raise ValueError("Too many exclusions")
                fields[key] += "\n" + line
                continue
            if key == "RRULE" and not value:
                raise ValueError("Empty recurrence")
            if key in fields:
                raise ValueError("Duplicate event property")
            fields[key] = line
    if stack:
        raise ValueError("Unclosed component")
    return tuple(sorted(result))
