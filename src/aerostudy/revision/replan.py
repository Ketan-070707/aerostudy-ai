"""Propose replacements for expired sessions using an explicit completion snapshot."""

from collections.abc import Iterable, Set
from dataclasses import dataclass
from datetime import datetime

from aerostudy.revision.priority import Plan, Session, plan
from aerostudy.revision.slots import Interval


@dataclass(frozen=True)
class Changes:
    updated: Plan
    missed: tuple[Session, ...]
    moves: tuple[tuple[Interval, Interval], ...]


def reschedule(
    previous: Plan,
    available: Iterable[Interval],
    busy: Iterable[Interval],
    *,
    now: datetime,
    completed: Set[Interval],
    reserved: Iterable[Interval] = (),
) -> Changes:
    """Keep other bookings fixed. The caller supplies all observed completions.

    Use the original session length and never manufacture a completion or a grade.
    """
    if now.utcoffset() is None:
        raise ValueError("Expected timezone-aware review time")
    missed = tuple(s for s in previous.sessions if s.slot.end <= now and s.slot not in completed)
    if not missed:
        return Changes(previous, (), ())
    old = {s.chapter.key: s.slot for s in missed}
    keep = tuple(s for s in previous.sessions if s.chapter.key not in old)
    lengths = {(s.slot.end - s.slot.start).total_seconds() / 60 for s in missed}
    if len(lengths) != 1 or not next(iter(lengths)).is_integer():
        raise ValueError("Expected uniform whole-minute slots")
    replacements = plan(
        (s.chapter for s in missed),
        available,
        busy,
        now=now,
        minutes=int(lengths.pop()),
        reserved=[*reserved, *(s.slot for s in keep)],
    )
    sessions = tuple(sorted((*keep, *replacements.sessions), key=lambda s: s.slot))
    updated = Plan(sessions, previous.unplaced + replacements.unplaced)
    moves = tuple((old[s.chapter.key], s.slot) for s in replacements.sessions)
    return Changes(updated, missed, moves)
