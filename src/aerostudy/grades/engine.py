"""Weighted averages and indicative S1 label matching, following the source in ipsa_s1.json."""

import math
import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from aerostudy.grades.rules import GradeError, Rules, number

# Priority matters when a project name also mentions Python.
_SUBJECTS = (
    ("Gp211", r"grand projet"),
    ("Gp212", r"rover"),
    ("In211", r"pratique de la programmation|python"),
    ("Ma211", r"calcul differentiel"),
    ("Ma212", r"integrales? multiples|curviligne"),
    ("Phv211", r"thermodynamique"),
    ("Mé213", r"resistance des materiaux|\brdm\b"),
    ("Mé212", r"mecanique du solide"),
    ("Mé211", r"conception mecanique|\bcao\b"),
    ("Phs213", r"electromagnetisme"),
    ("Phv212", r"physique des ondes|ondes mecaniques"),
    ("El211", r"electronique"),
    ("Aé211", r"aeronautique"),
    ("PHV213", r"physique de l.?univers"),
    ("Sh211", r"ethique|teds"),
    ("Mi211", r"gestion de projet"),
    ("Sh212", r"voltaire"),
    ("La211", r"business english|toeic"),
)
_TYPES = (
    ("Partiel", r"partiel"),
    ("Devoir sur table", r"devoir sur table|\bds\b"),
    ("TP", r"\btp\b|travaux pratiques"),
    ("Contrôle continu", r"controle continu|\bcc\b"),
    ("Projet", r"projet"),
    ("Colle", r"colle"),
)


def _normalize(label: str) -> str:
    plain = re.sub(r"[\u0300-\u036f]", "", unicodedata.normalize("NFD", label))
    return " ".join(plain.lower().split())


def parse_score(text: str) -> float | None:
    """Parse a single mark. Only an empty field represents a missing score."""
    value = text.strip().replace(",", ".")
    if not value:
        return None
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value):
        raise GradeError("Invalid mark format")
    score = number(float(value))
    if score > 20:
        raise GradeError("Score exceeds 20")
    return score


def classify(label: str) -> str:
    """Identify an assessment type from a raw Auriga description."""
    text = _normalize(label)
    return next((kind for kind, pattern in _TYPES if re.search(pattern, text, re.ASCII)), "Autre")


def _match(label: str) -> str | None:
    text = _normalize(label)
    for code, pattern in _SUBJECTS:
        if hit := re.search(pattern, text, re.ASCII):
            if re.match(r"\s*(-\s*)?(2|ii)\b", text[hit.end() :], re.ASCII):
                return None
            return code
    return None


@dataclass(frozen=True)
class Grade:
    label: str
    kind: str
    score: float | None
    subject_code: str | None = None


@dataclass(frozen=True)
class UnitResult:
    mean: float | None
    complete: bool


@dataclass(frozen=True)
class Report:
    assignments: tuple[str | None, ...]
    subjects: dict[str, float | None]
    units: dict[str, UnitResult]
    credits: float
    mean: float | None

    @property
    def provisional(self) -> bool:
        return any(not u.complete for u in self.units.values())


def _mean(values: Iterable[tuple[float | None, float]]) -> float | None:
    active = [(x, w) for x, w in values if x is not None and w > 0]
    if not active:
        return None
    # Scaling by a power of two preserves binary precision and avoids weight overflow.
    _, exponent = math.frexp(max(w for _, w in active))
    scaled = [(x, math.ldexp(w, -exponent)) for x, w in active]
    return math.fsum(x * w for x, w in scaled) / math.fsum(w for _, w in scaled)


def calculate(
    rules: Rules, grades: Iterable[Grade], *, overrides: Mapping[str, float] | None = None
) -> Report:
    """Compute one semester, retaining unassigned rows and unavailable means."""
    weights = dict(rules.weights)
    for kind, value in (overrides or {}).items():
        if not kind.strip():
            raise GradeError("Missing assessment type")
        weights[kind] = number(value)
    buckets: dict[str, list[tuple[float, float]]] = {}
    names: dict[str, str | None] = {}
    for unit in rules.units:
        for subject in unit.subjects:
            buckets[subject.code] = []
            names[subject.name] = None if subject.name in names else subject.code
    assignments: list[str | None] = []
    for grade in grades:
        if grade.subject_code is not None:
            code = grade.subject_code
            if code not in buckets:
                raise GradeError("Unknown explicit subject code")
        elif rules.matcher == "ipsa_s1":
            code = _match(grade.label)
        else:
            code = grade.label if grade.label in buckets else names.get(grade.label)
        if code not in buckets:
            code = None
        assignments.append(code)
        if grade.score is None:
            continue
        score = number(grade.score)
        if score > 20:
            raise GradeError("Score exceeds 20")
        if code is not None:
            buckets[code].append((score, weights.get(grade.kind, 1)))
    subjects = {k: _mean(items) for k, items in buckets.items()}
    units: dict[str, UnitResult] = {}
    included: list[tuple[float, float]] = []
    for unit in rules.units:
        pairs = [(subjects[m.code], m.weight) for m in unit.subjects if m.weight > 0]
        mean = _mean(pairs)
        units[unit.code] = UnitResult(mean, all(x is not None for x, _ in pairs))
        if mean is not None:
            included.append((mean, unit.ects))
    try:
        credits = math.fsum(w for _, w in included)
    except OverflowError as exc:
        raise GradeError("Credit total out of range") from exc
    return Report(tuple(assignments), subjects, units, credits, _mean(included))
