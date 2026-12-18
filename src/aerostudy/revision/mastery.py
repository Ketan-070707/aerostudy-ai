"""Chapter-level weighted performance from graded answers, independent of storage."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import fsum

HALF_LIFE = timedelta(days=30)
RECENT = timedelta(days=7)


def _utc(instant: datetime) -> datetime:
    if instant.utcoffset() is None:
        raise ValueError("An absolute timestamp is required")
    return instant.astimezone(UTC)


@dataclass(frozen=True)
class Answer:
    """One graded answer. Chapter identifiers must be unique across subjects."""

    chapter_id: str
    answered_at: datetime
    fraction: float

    def __post_init__(self) -> None:
        if not self.chapter_id.strip():
            raise ValueError("Missing chapter identifier")
        if not 0 <= self.fraction <= 1:
            raise ValueError("Expected a fraction between zero and one")
        object.__setattr__(self, "answered_at", _utc(self.answered_at))


@dataclass(frozen=True)
class Mastery:
    percent: float
    total: int
    last_seven_days: int


def mastery(chapter_id: str, answers: Iterable[Answer], as_of: datetime) -> Mastery | None:
    """Return weighted accuracy and raw counts, or None without eligible observations.

    Each 30 days halves the relative weight of an answer. Silence alone does not
    change the mean. Recent answers fall in the rolling UTC interval (t - 7d, t].
    """
    now = _utc(as_of)
    eligible = [a for a in answers if a.chapter_id == chapter_id and a.answered_at <= now]
    if not eligible:
        return None

    # Cancel the common time factor so even very old histories have a unit weight.
    newest = max(a.answered_at for a in eligible)
    weights = [2.0 ** ((a.answered_at - newest) / HALF_LIFE) for a in eligible]
    earned = fsum(a.fraction * w for a, w in zip(eligible, weights, strict=True))
    recent = sum(now - a.answered_at < RECENT for a in eligible)
    return Mastery(100 * (earned / fsum(weights)), len(eligible), recent)
