from datetime import UTC, datetime, timedelta, timezone

import pytest

from aerostudy.revision.history import study_week
from aerostudy.revision.profile import Preferences, SubjectTime, subject_times
from aerostudy.revision.week import Agenda, Booking


def test_subject_history() -> None:
    zone = timezone(timedelta(hours=1))
    monday = datetime(2026, 12, 14, tzinfo=zone)
    now = monday + timedelta(hours=12)
    agenda = Agenda(
        (
            Booking("RDM", "", monday - timedelta(days=20), 50, True),
            Booking(" rdm ", "", monday - timedelta(minutes=10), 25, True),
            Booking("Maths", "", now - timedelta(hours=1), 40, True),
            Booking("Maths", "", now, 50, True),
            Booking("Ignored", "", monday + timedelta(hours=1), 25),
        )
    )
    result = subject_times(agenda, now, zone)
    assert result == [SubjectTime("Maths", 40, 0, 40), SubjectTime("RDM", 15, 10, 75)]
    assert sum(row.week for row in result) == study_week(agenda, now, zone).total
    assert subject_times(Agenda(), now, UTC) == []
    with pytest.raises(ValueError):
        subject_times(agenda, now.replace(tzinfo=None), zone)


def test_preferences() -> None:
    saved = Preferences("teacher", "beginner")
    assert Preferences.decode(saved.encode(), ("teacher",)) == saved
    for data in (
        b"{}",
        b"broken",
        b"[]" * 3000,
        saved.encode().replace(b"1", b"true"),
        Preferences("teacher", "custom").encode(),
        Preferences("other", "expert").encode(),
    ):
        with pytest.raises(ValueError):
            Preferences.decode(data, ("teacher",))
