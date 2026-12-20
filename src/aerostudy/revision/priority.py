"""Plan one review per outstanding chapter without mutating observed results."""

import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from aerostudy.revision.slots import Interval, propose_slots


@dataclass(frozen=True)
class Chapter:
    subject: str
    name: str
    deadline: datetime
    coefficient: float
    mastery: float | None
    current: float | None
    target: float

    def __post_init__(self) -> None:
        if not self.subject.strip() or not self.name.strip() or self.deadline.utcoffset() is None:
            raise ValueError("Missing subject, chapter or timezone")
        if (
            not math.isfinite(self.coefficient)
            or self.coefficient <= 0
            or not 0 <= self.target <= 20
        ):
            raise ValueError("Invalid weight or target")
        if self.mastery is not None and not 0 <= self.mastery <= 100:
            raise ValueError("Invalid mastery")
        if self.current is not None and not 0 <= self.current <= 20:
            raise ValueError("Invalid grade")
        object.__setattr__(self, "deadline", self.deadline.astimezone(UTC))

    @property
    def key(self) -> tuple[str, str]:
        return self.subject, self.name


@dataclass(frozen=True)
class Session:
    chapter: Chapter
    slot: Interval
    urgency: float
    gap: float
    remaining: int

    @property
    def priority(self) -> float:
        return self.urgency * self.chapter.coefficient * self.gap * self.remaining


@dataclass(frozen=True)
class Plan:
    sessions: tuple[Session, ...]
    unplaced: tuple[Chapter, ...]


def plan(
    chapters: Iterable[Chapter],
    available: Iterable[Interval],
    busy: Iterable[Interval],
    *,
    now: datetime,
    minutes: int,
    reserved: Iterable[Interval] = (),
) -> Plan:
    pending: dict[tuple[str, str], Chapter] = {}
    for c in chapters:
        if c.key in pending:
            raise ValueError("Duplicate chapter")
        pending[c.key] = c
    slots = propose_slots(
        available, busy, minutes=minutes, count=len(pending), not_before=now, reserved=reserved
    )
    sessions: list[Session] = []
    for slot in slots:
        eligible = [c for c in pending.values() if c.deadline >= slot.end]
        if not eligible:
            break
        counts = Counter(c.subject for c in eligible)
        previous = sessions[-1].chapter.subject if sessions else None
        candidates: list[Session] = []
        for c in eligible:
            days = (c.deadline - slot.start).total_seconds() / 86400
            # Fall back to the observed mark, then the full target gap if unknown.
            estimate = c.mastery / 100 if c.mastery is not None else (c.current or 0) / 20
            candidates.append(
                Session(
                    c, slot, 1 / max(1, days), max(0, c.target / 20 - estimate), counts[c.subject]
                )
            )
        chosen = min(
            candidates,
            key=lambda s: (
                s.chapter.subject == previous,
                -s.priority,
                s.chapter.deadline,
                s.chapter.key,
            ),
        )
        sessions.append(chosen)
        del pending[chosen.chapter.key]
    return Plan(tuple(sessions), tuple(pending[k] for k in sorted(pending)))
