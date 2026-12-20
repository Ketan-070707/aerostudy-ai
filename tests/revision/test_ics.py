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


def test_weekly_exclusions_and_duration() -> None:
    data = calendar(
        "DTSTART:20261221T100000Z\nDURATION:PT1H30M\nRRULE:FREQ=WEEKLY;COUNT=4;BYDAY=MO,WE\nEXDATE:20261223T100000Z"
    )
    slots = busy_intervals(data, local=UTC)
    assert [s.start.day for s in slots] == [21, 28, 30]
    assert all(s.end - s.start == timedelta(minutes=90) for s in slots)


def test_until_inclusive() -> None:
    data = calendar(
        "DTSTART;VALUE=DATE:20261220\nDURATION:P2D\nRRULE:FREQ=DAILY;INTERVAL=3;UNTIL=20261226"
    )
    slots = busy_intervals(data, local=UTC)
    assert [s.start.day for s in slots] == [20, 23, 26]
    assert slots[-1].end.day == 28


@pytest.mark.parametrize(
    "extra",
    [
        "DURATION:PT0S",
        "DURATION:-PT1H",
        "DURATION:PT1H\nDTEND:20261221T120000Z",
        "DURATION:PT1H\nRRULE:FREQ=DAILY;COUNT=1000000",
        "DURATION:PT1H\nRRULE:FREQ=MONTHLY;COUNT=3",
    ],
)
def test_unsupported(extra: str) -> None:
    with pytest.raises(ValueError):
        busy_intervals(calendar("DTSTART:20261221T100000Z\n" + extra), local=UTC)


def test_ics_blocks_planner() -> None:
    from aerostudy.revision.priority import Chapter, plan

    events = busy_intervals(
        calendar("DTSTART:20261221T100000Z\nDURATION:PT30M\nRRULE:FREQ=DAILY;COUNT=2"), local=UTC
    )
    start = datetime(2026, 12, 22, 10, tzinfo=UTC)
    end = start + timedelta(hours=1)
    result = plan(
        [Chapter("A", "B", end, 1, 25, 10, 15)],
        [Interval(start, end)],
        events,
        now=start,
        minutes=30,
    )
    assert result.sessions[0].slot == Interval(events[1].end, end)
