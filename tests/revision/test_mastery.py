from datetime import UTC, datetime, timedelta, timezone

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.revision.mastery import Answer, mastery

NOW = datetime(2026, 12, 18, 12, tzinfo=UTC)
DAY = timedelta(days=1)


def test_empty_and_future_are_not_failures() -> None:
    assert mastery("a", [], NOW) is None
    assert mastery("a", [Answer("b", NOW, 1), Answer("a", NOW + DAY, 0)], NOW) is None
    zero = mastery("a", [Answer("a", NOW, 0)], NOW)
    assert zero and zero.percent == 0


def test_half_life_and_partial_credit() -> None:
    answers = [Answer("a", NOW - 30 * DAY, 0), Answer("a", NOW, 0.75), Answer("b", NOW, 1)]
    report = mastery("a", answers, NOW)
    assert report and report.percent == pytest.approx(50)
    assert (report.total, report.last_seven_days) == (2, 1)


def test_rolling_week_and_timezones() -> None:
    boundary = (NOW - 7 * DAY).astimezone(timezone(timedelta(hours=2)))
    report = mastery(
        "a", [Answer("a", boundary, 1), Answer("a", boundary + timedelta(seconds=1), 1)], NOW
    )
    assert report and (report.total, report.last_seven_days) == (2, 1)


def test_very_old_history() -> None:
    old = datetime(1800, 1, 1, tzinfo=UTC)
    report = mastery("a", [Answer("a", old, 0.25)], NOW)
    assert report and report.percent == 25 and report.last_seven_days == 0


@pytest.mark.parametrize("fraction", [-0.1, 1.01, float("nan"), float("inf")])
def test_bad_fraction(fraction: float) -> None:
    with pytest.raises(ValueError):
        Answer("a", NOW, fraction)


def test_ambiguous_time() -> None:
    with pytest.raises(ValueError):
        Answer("a", NOW.replace(tzinfo=None), 1)
    with pytest.raises(ValueError):
        mastery("a", [], NOW.replace(tzinfo=None))


@given(st.lists(st.tuples(st.integers(0, 400), st.integers(0, 100)), min_size=1, max_size=40))
def test_order_independent_and_bounded(rows: list[tuple[int, int]]) -> None:
    answers = [Answer("a", NOW - age * DAY, points / 100) for age, points in rows]
    report = mastery("a", answers, NOW)
    assert report and 0 <= report.percent <= 100
    assert report == mastery("a", reversed(answers), NOW)
