"""Declared study durations, split at local midnight without assuming 24-hour days."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo

from aerostudy.revision.week import Agenda, Booking


@dataclass(frozen=True)
class StudyWeek:
    monday: date
    minutes: tuple[int, ...]
    today: tuple[Booking, ...]

    @property
    def total(self) -> int:
        return sum(self.minutes)


def study_week(agenda: Agenda, now: datetime, zone: tzinfo) -> StudyWeek:
    if now.utcoffset() is None:
        raise ValueError("Missing timezone")
    day = now.astimezone(zone).date()
    monday = day - timedelta(days=day.weekday())
    totals = [0] * 7
    sessions: list[Booking] = []
    for item in agenda.sessions:
        local = item.start.astimezone(zone).date()
        if local == day:
            sessions.append(item)
        if not item.done or item.slot.end > now.astimezone(UTC):
            continue
        if not monday - timedelta(days=1) <= local <= day:
            continue
        for offset in range(item.minutes):
            current = (item.start + timedelta(minutes=offset)).astimezone(zone).date()
            index = (current - monday).days
            if 0 <= index < 7:
                totals[index] += 1
    return StudyWeek(monday, tuple(totals), tuple(sessions))
