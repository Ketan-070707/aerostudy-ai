from datetime import UTC, datetime, timedelta

import pytest

from aerostudy.revision.priority import Chapter, plan
from aerostudy.revision.slots import Interval

T = datetime(2026, 12, 19, 10, tzinfo=UTC)
D = timedelta(days=1)
WINDOW = Interval(T, T + timedelta(hours=2))


def test_priority_and_spacing() -> None:
    a = Chapter("Math", "A", T + D, 2, 40, 9, 16)
    b = Chapter("Math", "B", T + D, 2, 50, 9, 16)
    c = Chapter("Physics", "C", T + 2 * D, 1, 30, 10, 14)
    items = [b, c, a]
    result = plan(items, [WINDOW], [], now=T, minutes=30)
    assert [s.chapter for s in result.sessions] == [a, c, b]
    assert result.sessions[0].priority == pytest.approx(1.6)
    assert result.sessions[0].remaining == 2
    assert not result.unplaced
    assert result == plan(reversed(items), [WINDOW], [], now=T, minutes=30)
    assert a.mastery == 40


def test_cutoff_and_missing_observation() -> None:
    a = Chapter("Math", "A", T + D, 2, None, 10, 15)
    b = Chapter("Physics", "B", T + timedelta(minutes=29), 1, 0, None, 20)
    result = plan([a, b], [WINDOW], [], now=T, minutes=30)
    assert result.unplaced == (b,)
    assert result.sessions[0].priority == pytest.approx(0.5)
    assert a.mastery is None
    with pytest.raises(ValueError):
        plan([a, a], [WINDOW], [], now=T, minutes=30)
    with pytest.raises(ValueError):
        Chapter("X", "Y", T, 1, 101, None, 20)
