from datetime import UTC, datetime, timedelta

from aerostudy.revision.priority import Chapter, plan
from aerostudy.revision.replan import reschedule
from aerostudy.revision.slots import Interval


def test_move_and_repeat() -> None:
    t = datetime(2026, 12, 19, 10, tzinfo=UTC)
    step = timedelta(minutes=30)
    chapters = [Chapter(c, "one", t + 6 * step, 1, 20, 10, 16) for c in "ABC"]
    windows = [Interval(t, t + 6 * step)]
    initial = plan(chapters, windows, [], now=t, minutes=30)
    done, missed, future = initial.sessions
    busy = [Interval(t + 3 * step, t + 4 * step)]
    change = reschedule(initial, windows, busy, now=t + 2 * step, completed={done.slot})
    assert change.missed == (missed,)
    assert change.updated.sessions[:2] == (done, future)
    replacement = change.updated.sessions[2]
    assert replacement.slot.start == t + 4 * step
    assert change.moves == ((missed.slot, replacement.slot),)
    assert replacement.chapter == missed.chapter
    assert not change.updated.unplaced
    assert (
        reschedule(change.updated, windows, busy, now=t + 2 * step, completed={done.slot}).updated
        == change.updated
    )
    full = reschedule(
        initial,
        windows,
        [Interval(t + 3 * step, t + 6 * step)],
        now=t + 2 * step,
        completed={done.slot},
    )
    assert full.updated.unplaced == (missed.chapter,)
    assert not full.moves
    assert initial.sessions[1] == missed
