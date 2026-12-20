"""Immutable weekly calendar edits. Imported obligations contain only occupied times."""

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from aerostudy.revision.slots import Interval


@dataclass(frozen=True)
class Booking:
    subject: str
    chapter: str
    start: datetime
    minutes: int
    done: bool = False

    def __post_init__(self) -> None:
        if not self.subject.strip() or max(len(self.subject), len(self.chapter)) > 120:
            raise ValueError("Invalid title")
        if type(self.minutes) is not int or not 25 <= self.minutes <= 50:
            raise ValueError("Invalid duration")
        if self.start.utcoffset() is None or type(self.done) is not bool:
            raise ValueError("Invalid booking")
        object.__setattr__(self, "start", self.start.astimezone(UTC))

    @property
    def slot(self) -> Interval:
        return Interval(self.start, self.start + timedelta(minutes=self.minutes))


@dataclass(frozen=True)
class Agenda:
    sessions: tuple[Booking, ...] = ()
    busy: tuple[Interval, ...] = ()

    def __post_init__(self) -> None:
        if len(self.busy) > 4096 or len(self.sessions) > 4096:
            raise ValueError("Agenda capacity exceeded")
        ordered = sorted(self.sessions, key=lambda x: x.start)
        blocks = sorted(set(self.busy))
        index = 0
        for n, event in enumerate(ordered):
            if n and ordered[n - 1].slot.end > event.start:
                raise ValueError("Sessions overlap")
            while index < len(blocks) and blocks[index].end <= event.start:
                index += 1
            if index < len(blocks) and blocks[index].start < event.slot.end:
                raise ValueError("Occupied interval")
        object.__setattr__(self, "sessions", tuple(ordered))
        object.__setattr__(self, "busy", tuple(blocks))

    def remove(self, item: Booking) -> "Agenda":
        items = list(self.sessions)
        items.remove(item)
        return Agenda(tuple(items), self.busy)

    def put(self, item: Booking, original: Booking | None = None) -> "Agenda":
        base = self.remove(original) if original else self
        return Agenda((*base.sessions, item), self.busy)

    def import_busy(self, blocks: Iterable[Interval]) -> "Agenda":
        return Agenda(self.sessions, tuple(blocks))

    def encode(self) -> bytes:
        return json.dumps(
            {
                "version": 1,
                "sessions": [
                    [s.subject, s.chapter, s.start.isoformat(), s.minutes, s.done]
                    for s in self.sessions
                ],
                "busy": [[b.start.isoformat(), b.end.isoformat()] for b in self.busy],
            }
        ).encode()

    @classmethod
    def decode(cls, data: bytes) -> "Agenda":
        try:
            raw = json.loads(data)
            if raw["version"] != 1:
                raise ValueError("Unsupported agenda version")
            sessions = tuple(
                Booking(a, b, datetime.fromisoformat(t), m, d) for a, b, t, m, d in raw["sessions"]
            )
            busy = tuple(
                Interval(datetime.fromisoformat(a), datetime.fromisoformat(b))
                for a, b in raw["busy"]
            )
            return cls(sessions, busy)
        except (TypeError, KeyError, AttributeError, RecursionError, OverflowError) as exc:
            raise ValueError("Invalid agenda") from exc
