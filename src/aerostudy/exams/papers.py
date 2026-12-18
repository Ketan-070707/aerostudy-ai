"""Validated paper templates and durable, versioned mock exam sessions."""

import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import select, update

from aerostudy.core.errors import AeroStudyError
from aerostudy.database.engine import Database
from aerostudy.database.models import ExamAnalysis, ExamAttempt, LearningAttempt
from aerostudy.exams.exercises import TOPICS, Exercise, generate

KINDS = (*TOPICS, "mc", "open")


class PaperError(AeroStudyError):
    default_message_key = "exam.invalid"


@dataclass(frozen=True)
class Item:
    section: str
    topic: str
    points: float
    minutes: int
    method: str
    question: str = ""
    key: str = ""
    choices: str = ""

    def options(self) -> list[str]:
        return [s.strip() for s in self.choices.split("|")]

    def validate(self) -> None:
        for field in (self.section, self.method, self.question, self.key, self.choices):
            if type(field) is not str or len(field) > 2000 or "\0" in field:
                raise PaperError()
            field.encode("utf8")
        if not self.section.strip() or not self.method.strip() or self.topic not in KINDS:
            raise PaperError()
        if (
            type(self.minutes) is not int
            or not 1 <= self.minutes <= 360
            or type(self.points) not in (int, float)
            or not 0 < self.points <= 100
        ):
            raise PaperError()
        if self.topic in ("mc", "open") and not (self.question.strip() and self.key.strip()):
            raise PaperError()
        if self.topic == "mc":
            options = self.options()
            if (
                not 2 <= len(options) <= 6
                or len(set(options)) != len(options)
                or "" in options
                or self.key not in options
            ):
                raise PaperError()


def validate(items: list[Item]) -> None:
    if not 1 <= len(items) <= 60:
        raise PaperError()
    for item in items:
        item.validate()


def parse_analysis(text: str) -> list[Item]:
    try:
        data: object = json.loads(text.strip().removeprefix("```json").removesuffix("```"))
        if not isinstance(data, list):
            raise PaperError()
        items = [Item(**row) for row in cast(list[dict[str, Any]], data)]
        validate(items)
        return items
    except (TypeError, ValueError, RecursionError) as exc:
        raise PaperError() from exc


@dataclass
class Summary:
    count: int
    points: dict[str, float]
    frequency: Counter[str]
    methods: Counter[str]
    sections: Counter[str]


def stats(papers: list[list[Item]]) -> Summary:
    result = Summary(len(papers), {}, Counter(), Counter(), Counter())
    for paper in papers:
        result.frequency.update({i.topic for i in paper})
        result.sections.update({i.section for i in paper})
        for item in paper:
            result.points[item.section] = result.points.get(item.section, 0) + item.points
            result.methods[item.method] += 1
    return result


@dataclass(frozen=True)
class Question:
    item: Item
    exercise: Exercise | None


def prepare(items: list[Item], seed: int) -> list[Question]:
    validate(items)
    return [
        Question(item, generate(item.topic, seed + i) if item.topic in TOPICS else None)
        for i, item in enumerate(items)
    ]


@dataclass
class Attempt:
    id: int
    title: str
    items: list[Question]
    answers: list[str]
    index: int
    deadline: int
    closed: bool
    version: int

    def remaining(self, now: int) -> int:
        return max(0, self.deadline - now) if not self.closed else 0


def read_attempt(row: ExamAttempt) -> Attempt:
    questions: list[Question] = []
    for entry in json.loads(row.questions):
        ex = entry["exercise"]
        questions.append(Question(Item(**entry["item"]), Exercise(**ex) if ex else None))
    return Attempt(
        row.id,
        row.title,
        questions,
        json.loads(row.answers),
        row.position,
        row.deadline,
        row.closed,
        row.version,
    )


class Papers:
    def __init__(self, db: Database):
        self.db = db

    def save_analysis(self, doc: str, title: str, items: list[Item]) -> None:
        validate(items)
        with self.db.session() as s:
            s.merge(
                ExamAnalysis(id=doc, title=title, content=json.dumps([asdict(i) for i in items]))
            )

    def analysis(self, doc: str) -> list[Item]:
        with self.db.session() as s:
            row = s.get(ExamAnalysis, doc)
            return parse_analysis(row.content) if row else []

    def summary(self, available: set[str] | None = None) -> Summary:
        query = select(ExamAnalysis.content)
        if available is not None:
            query = query.where(ExamAnalysis.id.in_(available))
        with self.db.session() as s:
            return stats([parse_analysis(raw) for raw in s.scalars(query)])

    def latest(self) -> Attempt | None:
        with self.db.session() as s:
            row = s.scalar(select(ExamAttempt).order_by(ExamAttempt.id.desc()).limit(1))
            return read_attempt(row) if row else None

    def start(self, title: str, questions: list[Question], now: int) -> Attempt:
        validate([q.item for q in questions])
        with self.db.session() as s:
            if s.scalar(select(ExamAttempt.id).where(ExamAttempt.closed.is_(False))) is not None:
                raise PaperError(message_key="exam.active")
            row = ExamAttempt(
                title=title,
                questions=json.dumps([asdict(q) for q in questions]),
                answers=json.dumps([""] * len(questions)),
                position=0,
                deadline=now + 60 * sum(q.item.minutes for q in questions),
                closed=False,
                version=0,
            )
            s.add(row)
            s.flush()
            return read_attempt(row)

    def change(
        self,
        run: Attempt,
        now: int,
        *,
        answer: str | None = None,
        index: int | None = None,
        finish: bool = False,
    ) -> None:
        if run.closed or (not run.remaining(now) and (answer is not None or not finish)):
            raise PaperError(message_key="exam.closed")
        answers = run.answers.copy()
        if answer is not None:
            answers[run.index] = answer
        pos = run.index if index is None else index
        if not 0 <= pos < len(run.items):
            raise PaperError()
        with self.db.session() as s:
            changed = s.scalar(
                update(ExamAttempt)
                .where(
                    ExamAttempt.id == run.id,
                    ExamAttempt.version == run.version,
                    ExamAttempt.closed.is_(False),
                )
                .values(
                    answers=json.dumps(answers),
                    position=pos,
                    closed=finish,
                    version=run.version + 1,
                )
                .returning(ExamAttempt.id)
            )
            if changed is None:
                raise PaperError(message_key="exam.stale")
            if finish:
                stamp = datetime.fromtimestamp(min(now, run.deadline), UTC).replace(tzinfo=None)
                for i, q in enumerate(run.items):
                    chapter = (
                        "topic:" + q.item.topic if q.exercise else f"exam:{run.id}:{q.item.section}"
                    )
                    s.add(
                        LearningAttempt(
                            exam_id=run.id,
                            position=i,
                            chapter=chapter,
                            topic=q.item.topic if q.exercise else "course",
                            answered=stamp,
                        )
                    )
        run.index = pos
        run.answers = answers
        run.closed = finish
        run.version += 1
