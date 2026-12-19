from datetime import UTC, datetime, timedelta, timezone

import pytest

from aerostudy.revision.ics import busy_intervals
from aerostudy.revision.slots import Interval


def calendar(body: str) -> bytes:
    return (
        "BEGIN:VCALENDAR\nVERSION:2.0\nBEGIN:VEVENT\n" + body + "\nEND:VEVENT\nEND:VCALENDAR"
    ).encode()


def test_import() -> None:
    data = calendar(
        "DTSTART:20261219T10\r\n 0000Z\nDTEND:20261219T110000Z\nEND:VEVENT\n"
        "BEGIN:VEVENT\nDTSTART;VALUE=DATE:20261220"
    )
    assert busy_intervals(data, local=UTC) == (
        Interval(datetime(2026, 12, 19, 10, tzinfo=UTC), datetime(2026, 12, 19, 11, tzinfo=UTC)),
        Interval(datetime(2026, 12, 20, tzinfo=UTC), datetime(2026, 12, 21, tzinfo=UTC)),
    )


def test_zones() -> None:
    data = calendar("DTSTART;TZID=Campus:20261219T100000\nDTEND;TZID=Campus:20261219T110000")
    with pytest.raises(ValueError):
        busy_intervals(data, local=UTC)
    slots = busy_intervals(data, local=UTC, zones={"Campus": timezone(timedelta(hours=1))})
    assert slots[0].start.hour == 9


@pytest.mark.parametrize("line", ["STATUS:CANCELLED", "TRANSP:TRANSPARENT"])
def test_free(line: str) -> None:
    assert not busy_intervals(calendar(line), local=UTC)


@pytest.mark.parametrize(
    "body",
    ["DTSTART:20261219T100000", "DTSTART:bad", "DTSTART;VALUE=DATE:20261219\nRRULE:FREQ=DAILY"],
)
def test_fail_closed(body: str) -> None:
    with pytest.raises(ValueError):
        busy_intervals(calendar(body), local=UTC)
