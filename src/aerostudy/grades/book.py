"""Local grade book, what-if projections and chronological subject history."""

import json
import math
import os
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from tempfile import NamedTemporaryFile

from aerostudy.grades.engine import Grade, Report, calculate
from aerostudy.grades.rules import GradeError, Rules, ipsa_s1, number

STATES = ("real", "future", "excused", "absent")
LIMIT = 5000


@dataclass(frozen=True)
class Entry:
    label: str
    kind: str
    score: float | None
    day: date | None
    subject: str | None = None
    status: str = "real"

    def __post_init__(self) -> None:
        for text in (self.label, self.kind):
            if type(text) is not str or not text.strip() or len(text) > 500 or "\0" in text:
                raise GradeError()
        if self.status not in STATES or (
            self.subject is not None and type(self.subject) is not str
        ):
            raise GradeError()
        if self.score is not None and (number(self.score) > 20 or self.status in STATES[2:]):
            raise GradeError()
        if self.status == "future" and self.score is None:
            raise GradeError()

    def grade(self, simulate: bool = False) -> Grade:
        score = self.score if simulate or self.status != "future" else None
        return Grade(self.label, self.kind, score, self.subject)


@dataclass(frozen=True)
class Book:
    rules: Rules
    entries: list[Entry]

    def __post_init__(self) -> None:
        if len(self.entries) > LIMIT:
            raise GradeError(message_key="grades.limit")

    def report(self, simulate: bool = False) -> Report:
        return calculate(self.rules, (e.grade(simulate) for e in self.entries))

    @property
    def absences(self) -> tuple[int, int]:
        return (
            sum(e.status == "excused" for e in self.entries),
            sum(e.status == "absent" for e in self.entries),
        )

    def encode(self) -> str:
        self.report(True)
        return json.dumps(
            {
                "schema": 1,
                "rules": json.loads(self.rules.to_json()),
                "entries": [asdict(e) for e in self.entries],
            },
            ensure_ascii=False,
            default=str,
            allow_nan=False,
        )

    @classmethod
    def decode(cls, text: str) -> "Book":
        try:
            raw = json.loads(text)
            if raw["schema"] != 1 or not isinstance(raw["entries"], list):
                raise GradeError()
            entries: list[Entry] = []
            for row in raw["entries"]:
                if row["day"] is not None:
                    row["day"] = date.fromisoformat(row["day"])
                entries.append(Entry(**row))
            book = cls(Rules.from_json(json.dumps(raw["rules"])), entries)
            book.report(True)
            return book
        except (KeyError, TypeError, ValueError, RecursionError) as exc:
            raise GradeError() from exc


def required(book: Book, subject: str, kind: str, target: float, scope: str) -> float | None:
    """Minimum mark on a new assessment, including any existing simulations."""
    if number(target) > 20 or scope not in ("general", "unit", "subject"):
        raise GradeError()
    unit = next((u for u in book.rules.units if any(m.code == subject for m in u.subjects)), None)
    if unit is None:
        raise GradeError()
    base = [e.grade(True) for e in book.entries]

    def outcome(cents: int) -> float | None:
        result = calculate(book.rules, [*base, Grade(subject, kind, cents / 100, subject)])
        if scope == "unit":
            return result.units[unit.code].mean
        return result.mean if scope == "general" else result.subjects[subject]

    low, high = outcome(0), outcome(2000)
    if low is None or high is None or low == high:
        raise GradeError(message_key="grades.neutral")
    if high + 1e-12 < target:
        return None
    left, right = 0, 2000
    while left < right:
        mid = (left + right) // 2
        value = outcome(mid)
        assert value is not None
        if value + 1e-12 >= target:
            right = mid
        else:
            left = mid + 1
    return left / 100


def progress(book: Book, subject: str) -> list[tuple[int, float]]:
    """Running weighted average by assessment, undated entries last."""
    weights = dict(book.rules.weights)
    pairs = zip(book.entries, book.report().assignments, strict=True)
    records = sorted(
        (
            e
            for e, code in pairs
            if code == subject
            and e.status == "real"
            and e.score is not None
            and weights.get(e.kind, 1) > 0
        ),
        key=lambda e: e.day or date.max,
    )
    points: list[tuple[int, float]] = []
    _, exponent = math.frexp(max((weights.get(e.kind, 1) for e in records), default=1))
    total = weighted = 0.0
    for i, e in enumerate(records, 1):
        assert e.score is not None
        weight = math.ldexp(weights.get(e.kind, 1), -exponent)
        total += weight
        weighted += weight * e.score
        points.append((i, weighted / total if total else e.score))
    return points


def atomic(path: Path, data: bytes) -> None:
    temp: Path | None = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as out:
            temp = Path(out.name)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


class Store:
    def __init__(self, path: Path):
        self.path = path
        self.backup = path.with_suffix(".bak")
        self.previous: bytes | None = None

    def load(self) -> Book:
        if not self.path.exists():
            return Book(ipsa_s1(), [])
        data = self.path.read_bytes()
        try:
            result = Book.decode(data.decode("utf8"))
        except UnicodeError as exc:
            raise GradeError() from exc
        self.previous = data
        return result

    def save(self, book: Book) -> None:
        data = book.encode().encode("utf8")
        current = self.path.read_bytes() if self.path.exists() else None
        if current != self.previous:
            raise GradeError(message_key="grades.conflict")
        if current is not None:
            atomic(self.backup, current)
        atomic(self.path, data)
        self.previous = data
