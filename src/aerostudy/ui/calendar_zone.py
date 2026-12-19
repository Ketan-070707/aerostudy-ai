"""Qt-backed timezone lookup for hosts without an installed IANA database."""

from collections.abc import Iterator, Mapping
from datetime import UTC, datetime, timedelta, tzinfo

from PySide6.QtCore import QDate, QDateTime, QTime, QTimeZone


class CalendarZone(tzinfo):
    def __init__(self, name: str):
        key = name.encode()
        mapped = QTimeZone.windowsIdToDefaultIanaId(key)
        self.zone = QTimeZone(mapped or key)
        if not self.zone.isValid():
            raise ValueError("Unknown timezone")

    def utcoffset(self, dt: datetime | None) -> timedelta | None:
        if dt is None:
            return None
        mode = QDateTime.TransitionResolution
        value = QDateTime(
            QDate(dt.year, dt.month, dt.day),
            QTime(dt.hour, dt.minute, dt.second),
            self.zone,
            mode.PreferAfter if dt.fold else mode.PreferBefore,
        )
        if not value.isValid():
            raise ValueError("Invalid calendar time")
        return timedelta(seconds=value.offsetFromUtc())

    def fromutc(self, dt: datetime) -> datetime:
        if dt.tzinfo is not self:
            raise ValueError("Expected this timezone")
        instant = QDateTime.fromSecsSinceEpoch(int(dt.replace(tzinfo=UTC).timestamp()), self.zone)
        offset = timedelta(seconds=instant.offsetFromUtc())
        local = dt + offset
        return local.replace(fold=int(local.utcoffset() != offset))

    def dst(self, dt: datetime | None) -> timedelta | None:
        if dt is None:
            return None
        instant = QDateTime.fromSecsSinceEpoch(int(dt.timestamp()), self.zone)
        return timedelta(seconds=self.zone.daylightTimeOffset(instant))


class CalendarZones(Mapping[str, tzinfo]):
    def __init__(self) -> None:
        self.cache: dict[str, tzinfo] = {}

    def __getitem__(self, key: str) -> tzinfo:
        if key not in self.cache:
            if len(self.cache) >= 64:
                raise ValueError("Too many calendar zones")
            self.cache[key] = CalendarZone(key)
        return self.cache[key]

    def __len__(self) -> int:
        return len(self.cache)

    def __iter__(self) -> Iterator[str]:
        return iter(self.cache)
