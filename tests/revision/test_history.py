from datetime import UTC, datetime, timedelta, timezone

import pytest

from aerostudy.revision.history import study_week
from aerostudy.revision.week import Agenda, Booking


def test_local_week() -> None:
    zone = timezone(timedelta(hours=1))
    monday = datetime(2026, 12, 14, tzinfo=zone)
    previous = Booking("Maths", "", monday - timedelta(minutes=10), 25, True)
    now = monday + timedelta(hours=12)
    missed = Booking("RDM", "", now - timedelta(hours=1), 40)
    later = Booking("Phys", "", now + timedelta(hours=1), 30, True)
    agenda = Agenda((later, previous, missed))
    result = study_week(agenda, now, zone)
    assert result.today == (missed, later)
    assert result.minutes == (15, 0, 0, 0, 0, 0, 0)
    assert study_week(agenda, later.slot.end, zone).total == 45
    assert study_week(agenda.remove(previous), now, zone).total == 0
    with pytest.raises(ValueError):
        study_week(agenda, now.replace(tzinfo=None), zone)


def test_midnight_and_week_boundary() -> None:
    start = datetime(2026, 12, 15, 23, 50, tzinfo=UTC)
    agenda = Agenda((Booking("RDM", "", start, 50, True),))
    assert study_week(agenda, start, UTC).total == 0
    assert study_week(agenda, start + timedelta(hours=1), UTC).minutes == (0, 10, 40, 0, 0, 0, 0)
    assert study_week(agenda, start + timedelta(days=7), UTC).total == 0
