"""Pure allocation of candidate study slots. No calendar, clock or persistence."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import chain


def _utc(value: datetime) -> datetime:
    if value.utcoffset() is None:
        raise ValueError("Planning requires timezone-aware timestamps")
    return value.astimezone(UTC)


@dataclass(frozen=True, order=True)
class Interval:
    """A nonempty half-open interval, normalized to absolute instants."""

    start: datetime
    end: datetime

    def __post_init__(self) -> None:
        object.__setattr__(self, "start", _utc(self.start))
        object.__setattr__(self, "end", _utc(self.end))
        if self.end <= self.start:
            raise ValueError("End must follow start")


def _union(intervals: Iterable[Interval]) -> list[Interval]:
    merged: list[Interval] = []
    for current in sorted(intervals):
        if not merged or current.start > merged[-1].end:
            merged.append(current)
        elif current.end > merged[-1].end:
            merged[-1] = Interval(merged[-1].start, current.end)
    return merged


def propose_slots(
    available: Iterable[Interval],
    busy: Iterable[Interval],
    *,
    minutes: int,
    count: int,
    reserved: Iterable[Interval] = (),
    not_before: datetime | None = None,
) -> tuple[Interval, ...]:
    """Return up to count earliest complete sessions of the requested duration.

    Busy intervals are observations. Reserved intervals belong to the scenario
    under consideration. Neither input is modified or implicitly persisted.
    """
    if type(minutes) is not int or not 25 <= minutes <= 50:
        raise ValueError("Session length must be 25 to 50 whole minutes")
    if type(count) is not int or count < 0:
        raise ValueError("Expected a nonnegative session count")
    cutoff = _utc(not_before) if not_before is not None else None
    if not count:
        return ()
    duration = timedelta(minutes=minutes)
    blocks = iter(_union(chain(busy, reserved)))
    block = next(blocks, None)
    slots: list[Interval] = []
    for window in _union(available):
        cursor = max(window.start, cutoff) if cutoff is not None else window.start
        while window.end - cursor >= duration:
            while block is not None and block.end <= cursor:
                block = next(blocks, None)
            end = cursor + duration
            if block is not None and block.start < end:
                cursor = block.end
                continue
            slots.append(Interval(cursor, end))
            if len(slots) == count:
                return tuple(slots)
            cursor = end
    return tuple(slots)
