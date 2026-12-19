from datetime import UTC, datetime, timedelta

import pytest

from aerostudy.revision.slots import Interval
from aerostudy.revision.week import Agenda, Booking

T = datetime(2026, 12, 21, 8, tzinfo=UTC)


def test_edit_and_roundtrip() -> None:
    agenda = Agenda()
    a = Booking("RDM", "Flexion", T, 30)
    b = Booking("Math", "Matrices", T + timedelta(minutes=30), 45)
    agenda = agenda.put(a).put(b)
    with pytest.raises(ValueError):
        agenda.put(a)
    with pytest.raises(ValueError):
        agenda.put(Booking("RDM", "Flexion", T, 50), a)
    block = Interval(T - timedelta(hours=1), T)
    new = agenda.import_busy([block, block])
    assert new.busy == (block,)
    with pytest.raises(ValueError):
        new.import_busy([a.slot])
    assert Agenda.decode(new.encode()) == new
    assert new.remove(b).sessions == (a,)
    assert agenda.sessions == (a, b)


def test_resize_and_move() -> None:
    a = Booking("Math", "Vectors", T, 25)
    b = Booking("Math", "Vectors", T + timedelta(days=1), 50)
    assert Agenda().put(a).put(b, a).sessions == (b,)
    with pytest.raises(ValueError):
        Booking("X", "", T, 51)
    with pytest.raises(ValueError):
        Booking(" ", "", T, 30)
    with pytest.raises(ValueError):
        Agenda.decode(b"{}")
