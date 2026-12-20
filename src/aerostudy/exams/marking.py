"""Grade submitted attempts and schedule only explicitly approved corrections."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from aerostudy.database.engine import Database
from aerostudy.database.models import ExamAttempt, ExamReview, FlashCard, FlashDeck, LearningAttempt
from aerostudy.exams.exercises import grade
from aerostudy.exams.papers import Attempt, PaperError, Question, read_attempt


def evaluate(q: Question, answer: str) -> str:
    if not answer.strip():
        return "blank"
    if q.exercise:
        return grade(q.exercise, answer)
    if q.item.topic == "open":
        return "open"
    return "correct" if answer == q.item.key else "wrong"


@dataclass(frozen=True)
class Result:
    codes: list[str]
    earned: list[float | None]
    errors: list[int]
    score: float | None


def assess(run: Attempt, marks: dict[int, float]) -> Result:
    if not run.closed:
        raise PaperError()
    codes = [evaluate(q, a) for q, a in zip(run.items, run.answers, strict=True)]
    limits = [q.item.points for q in run.items]
    for i, value in marks.items():
        if not 0 <= i < len(codes) or codes[i] != "open" or not 0 <= value <= limits[i]:
            raise PaperError()
    earned = [
        marks.get(i) if code == "open" else limits[i] if code == "correct" else 0.0
        for i, code in enumerate(codes)
    ]
    errors = [i for i, n in enumerate(earned) if n is not None and n < limits[i]]
    score = (
        None
        if None in earned
        else round(20 * sum(n for n in earned if n is not None) / sum(limits), 2)
    )
    return Result(codes, earned, errors, score)


def _load(s: Session, attempt: int) -> tuple[Attempt, dict[int, float]]:
    row = s.get(ExamAttempt, attempt)
    if not row or not row.closed:
        raise PaperError()
    rows = s.scalars(select(ExamReview).where(ExamReview.attempt == attempt))
    return read_attempt(row), {r.position: r.points for r in rows if r.points is not None}


def _entry(s: Session, run: Attempt, i: int) -> ExamReview:
    item = run.items[i].item
    row = s.get(ExamReview, (run.id, i))
    if not row:
        row = ExamReview(attempt=run.id, position=i, chapter=item.section, method=item.method)
        s.add(row)
    return row


class Reviews:
    def __init__(self, db: Database):
        self.db = db

    def history(self) -> list[tuple[int, str]]:
        with self.db.session() as s:
            return [
                (r.id, r.title)
                for r in s.execute(
                    select(ExamAttempt.id, ExamAttempt.title)
                    .where(ExamAttempt.closed.is_(True))
                    .order_by(ExamAttempt.id.desc())
                )
            ]

    def load(self, attempt: int) -> tuple[Attempt, dict[int, float]]:
        with self.db.session() as s:
            return _load(s, attempt)

    def correct(self, attempt: int) -> Result:
        run, marks = self.load(attempt)
        result = assess(run, marks)
        with self.db.session() as s:
            for row in s.scalars(select(LearningAttempt).where(LearningAttempt.exam_id == attempt)):
                i = row.position
                assert i is not None
                if row.fraction is not None or result.codes[i] == "open":
                    continue
                row.fraction = float(result.codes[i] == "correct")
                row.error = None if row.fraction else result.codes[i]
        return result

    def save(self, attempt: int, i: int, value: float) -> None:
        with self.db.session() as s:
            run, marks = _load(s, attempt)
            assess(run, {**marks, i: value})
            _entry(s, run, i).points = value
            row = s.scalar(select(LearningAttempt).filter_by(exam_id=attempt, position=i))
            if row:
                row.fraction = value / run.items[i].item.points
                row.error = None if row.fraction == 1 else "partial"

    def plan(self) -> list[ExamReview]:
        with self.db.session() as s:
            return list(
                s.scalars(
                    select(ExamReview)
                    .where(ExamReview.scheduled.is_not(None))
                    .order_by(ExamReview.scheduled, ExamReview.attempt, ExamReview.position)
                )
            )

    def approve(self, attempt: int, cards: dict[int, tuple[str, str]]) -> None:
        with self.db.session() as s:
            run, marks = _load(s, attempt)
            result = assess(run, marks)
            if result.score is None or not cards or not cards.keys() <= set(result.errors):
                raise PaperError()
            for offset, (i, (front, back)) in enumerate(cards.items()):
                entry = _entry(s, run, i)
                if entry.scheduled or not front.strip() or not back.strip():
                    raise PaperError()
                entry.scheduled = date.today() + timedelta(days=offset // 3)
                subject = f"{run.title} · #{attempt}"
                deck = s.scalar(select(FlashDeck).filter_by(subject=subject, chapter=entry.chapter))
                if deck is None:
                    deck = FlashDeck(subject=subject, chapter=entry.chapter)
                    s.add(deck)
                    s.flush()
                s.add(
                    FlashCard(
                        deck_id=deck.id,
                        kind="basic",
                        front=front,
                        back=back,
                        state="",
                        due=datetime.now(UTC).replace(tzinfo=None),
                    )
                )
