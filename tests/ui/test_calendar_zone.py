from datetime import UTC, datetime

import pytest

from aerostudy.revision.ics import busy_intervals
from aerostudy.ui.calendar_zone import CalendarZones


@pytest.mark.parametrize("name", ["Romance Standard Time", "Europe/Paris"])
def test_spring(name: str) -> None:
    zones = CalendarZones()
    data = f"""BEGIN:VCALENDAR
BEGIN:VEVENT
DTSTART;TZID={name}:20260322T090000
DURATION:PT1H
RRULE:FREQ=WEEKLY;COUNT=2
END:VEVENT
END:VCALENDAR""".encode()
    events = busy_intervals(data, local=UTC, zones=zones)
    assert [s.start.hour for s in events] == [8, 7]
    assert events[1].start.astimezone(zones[name]).hour == 9
    assert events[1].end.hour == 8
    with pytest.raises(ValueError):
        busy_intervals(data.replace(b"090000", b"023000"), local=UTC, zones=zones)


def test_fall() -> None:
    zone = CalendarZones()["Europe/Paris"]
    for hour in (0, 1):
        instant = datetime(2026, 10, 25, hour, 30, tzinfo=UTC)
        local = instant.astimezone(zone)
        assert local.hour == 2 and local.fold == hour
        assert local.astimezone(UTC) == instant
