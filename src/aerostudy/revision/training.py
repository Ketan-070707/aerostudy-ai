"""Explain graded outcomes using the chapter weights and observed error codes."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select

from aerostudy.database.engine import Database
from aerostudy.database.models import LearningAttempt
from aerostudy.revision.mastery import Answer, Mastery, mastery


def record_comparison(db: Database, document: int, multiple: bool) -> None:
    """An unverified model proposal cannot determine a grade."""
    with db.session() as s:
        s.add(
            LearningAttempt(
                chapter=f"document:{document}",
                topic="mc" if multiple else "open",
                answered=datetime.now(UTC).replace(tzinfo=None),
            )
        )


def record(db: Database, topic: str, code: str, when: datetime) -> None:
    if when.utcoffset() is None:
        raise ValueError("Missing timezone")
    with db.session() as s:
        s.add(
            LearningAttempt(
                chapter="topic:" + topic,
                topic=topic,
                answered=when.astimezone(UTC).replace(tzinfo=None),
                fraction=float(code == "correct"),
                error=None if code == "correct" else code,
            )
        )


@dataclass(frozen=True)
class Report:
    chapter: str
    topic: str
    score: Mastery
    error: str | None
    count: int
    recent_rate: float
    previous_rate: float | None
    pending: bool


def reports(db: Database, now: datetime) -> list[Report]:
    if now.utcoffset() is None:
        raise ValueError("Missing timezone")
    groups: dict[str, list[LearningAttempt]] = defaultdict(list)
    query = (
        select(LearningAttempt)
        .where(
            LearningAttempt.fraction.is_not(None),
            LearningAttempt.answered <= now.astimezone(UTC).replace(tzinfo=None),
        )
        .order_by(LearningAttempt.answered.desc(), LearningAttempt.id.desc())
    )
    with db.session() as s:
        for row in s.scalars(query):
            groups[row.chapter].append(row)
    result: list[Report] = []
    for chapter, rows in groups.items():
        score = mastery(
            chapter,
            (
                Answer(chapter, r.answered.replace(tzinfo=UTC), r.fraction)
                for r in rows
                if r.fraction is not None
            ),
            now,
        )
        assert score
        counts = Counter(r.error for r in rows if r.error)
        error, count = counts.most_common(1)[0] if counts else (None, 0)
        rates = [r.error is not None and r.error == error for r in rows[:10]]
        result.append(
            Report(
                chapter,
                rows[0].topic,
                score,
                error,
                count,
                100 * sum(rates[:5]) / len(rates[:5]),
                100 * sum(rates[5:]) / len(rates[5:]) if len(rates) > 5 else None,
                rows[0].error is not None,
            )
        )
    return sorted(result, key=lambda r: (not r.pending, -r.count, r.score.percent))
