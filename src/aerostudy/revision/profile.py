"""Local aggregates and strictly enumerated teaching preferences (SPEC §8.16)."""

import json
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, tzinfo
from typing import cast

from aerostudy.revision.week import Agenda

LEVELS = ("beginner", "intermediate", "expert")


@dataclass(frozen=True)
class Preferences:
    mode: str = "detailed"
    level: str = "intermediate"

    def encode(self) -> bytes:
        return json.dumps({"version": 1, "mode": self.mode, "level": self.level}).encode()

    @classmethod
    def decode(cls, data: bytes, modes: Collection[str]) -> "Preferences":
        if len(data) > 4096:
            raise ValueError("Oversized preference file")
        try:
            decoded: object = json.loads(data)
        except RecursionError as exc:
            raise ValueError("Invalid preferences") from exc
        if not isinstance(decoded, dict):
            raise ValueError("Invalid preferences")
        raw = cast(dict[str, object], decoded)
        if set(raw) != {"version", "mode", "level"}:
            raise ValueError("Invalid preferences")
        version, mode, level = raw["version"], raw["mode"], raw["level"]
        if (
            type(version) is not int
            or version != 1
            or not isinstance(mode, str)
            or mode not in modes
            or not isinstance(level, str)
            or level not in LEVELS
        ):
            raise ValueError("Unsupported preferences")
        return cls(mode, level)


@dataclass(frozen=True)
class SubjectTime:
    subject: str
    week: int
    previous: int
    total: int


def subject_times(agenda: Agenda, now: datetime, zone: tzinfo) -> list[SubjectTime]:
    """Two local calendar weeks and lifetime total of elapsed, checked sessions."""
    if now.utcoffset() is None:
        raise ValueError("Missing timezone")
    day = now.astimezone(zone).date()
    monday = day - timedelta(days=day.weekday())
    previous = monday - timedelta(days=7)
    totals: dict[str, list[int]] = {}
    labels: dict[str, str] = {}
    for item in agenda.sessions:
        if not item.done or item.slot.end > now.astimezone(UTC):
            continue
        label = " ".join(item.subject.split())
        key = label.casefold()
        labels.setdefault(key, label)
        values = totals.setdefault(key, [0, 0, 0])
        values[2] += item.minutes
        if item.slot.end.astimezone(zone).date() < previous:
            continue
        for offset in range(item.minutes):
            current = (item.start + timedelta(minutes=offset)).astimezone(zone).date()
            if current >= monday:
                values[0] += 1
            elif current >= previous:
                values[1] += 1
    return [
        SubjectTime(labels[key], *totals[key])
        for key in sorted(totals, key=lambda k: (-totals[k][0], -totals[k][2], k))
    ]
