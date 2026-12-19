from datetime import UTC, datetime, timedelta, timezone

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.revision.slots import Interval, propose_slots

START = datetime(2026, 12, 21, 8, tzinfo=UTC)


def span(start: int, end: int) -> Interval:
    return Interval(START + timedelta(minutes=start), START + timedelta(minutes=end))


def test_overlaps_order_and_short_gaps() -> None:
    available = [span(120, 180), span(0, 100), span(60, 120), span(0, 100), span(210, 234)]
    busy = [span(40, 70), span(60, 75), span(-10, 10), span(135, 150), span(45, 50)]
    original = available.copy(), busy.copy()
    expected = (span(10, 40), span(75, 105), span(105, 135), span(150, 180))
    assert propose_slots(available, busy, minutes=30, count=5) == expected
    assert propose_slots(reversed(available), reversed(busy), minutes=30, count=5) == expected
    assert (available, busy) == original


def test_reservations_are_hypothetical_and_missed_slot_can_move() -> None:
    available = [span(0, 150)]
    busy = [span(50, 75)]
    initial = propose_slots(available, busy, minutes=25, count=2)
    assert initial == (span(0, 25), span(25, 50))
    moved = propose_slots(
        available, busy, minutes=25, count=1, reserved=initial[1:], not_before=initial[0].end
    )
    assert moved == (span(75, 100),)
    assert propose_slots(available, busy, minutes=25, count=2) == initial


def test_utc_and_boundaries() -> None:
    local = timezone(timedelta(hours=2))
    window = Interval(START.astimezone(local), span(0, 50).end.astimezone(local))
    assert propose_slots([window], [span(-1, 0), span(50, 51)], minutes=50, count=1) == (
        span(0, 50),
    )
    assert propose_slots([window], [span(-1, 51)], minutes=25, count=2) == ()
    assert propose_slots([window], [], minutes=50, count=0) == ()
    with pytest.raises(ValueError):
        span(1, 1)
    with pytest.raises(ValueError):
        span(1, 0)
    with pytest.raises(ValueError):
        Interval(START.replace(tzinfo=None), START)
    with pytest.raises(ValueError):
        propose_slots([], [], minutes=30, count=-1)


@pytest.mark.parametrize("duration", [24, 51])
def test_duration(duration: int) -> None:
    with pytest.raises(ValueError):
        propose_slots([], [], minutes=duration, count=1)


@given(
    st.lists(st.tuples(st.integers(-20, 180), st.integers(1, 80)), max_size=12), st.integers(25, 50)
)
def test_earliest_slots_against_minute_grid(events: list[tuple[int, int]], minutes: int) -> None:
    blocked = {i for start, length in events for i in range(start, start + length)}
    free = set(range(180)) - blocked
    expected: list[Interval] = []
    for start in range(181 - minutes):
        candidate = set(range(start, start + minutes))
        if candidate <= free:
            expected.append(span(start, start + minutes))
            free -= candidate
    busy = [span(start, start + length) for start, length in events]
    assert propose_slots([span(0, 180)], busy, minutes=minutes, count=10) == tuple(expected)
