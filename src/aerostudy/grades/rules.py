"""Versioned, editable grade rules. Imported configurations contain data only."""

import json
import math
from dataclasses import asdict, dataclass
from importlib.resources import files
from typing import Any, cast

from aerostudy.core.errors import AeroStudyError


class GradeError(AeroStudyError):
    default_message_key = "grades.invalid"


def number(value: object) -> float:
    if type(value) not in (int, float):
        raise GradeError("Expected a numeric value")
    try:
        n = float(cast(float, value))
    except OverflowError as exc:
        raise GradeError("Number out of range") from exc
    if not math.isfinite(n) or n < 0:
        raise GradeError("Expected a finite nonnegative value")
    return n


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise GradeError("Expected nonempty text without surrounding whitespace")
    return value


def _unique(entries: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(entries)
    if len(result) != len(entries):
        raise GradeError("Duplicate JSON field")
    return result


@dataclass(frozen=True)
class Subject:
    code: str
    name: str
    weight: float


@dataclass(frozen=True)
class Unit:
    code: str
    name: str
    ects: float
    subjects: tuple[Subject, ...]


@dataclass(frozen=True)
class Rules:
    name: str
    source: str
    indicative: bool
    matcher: str
    weights: tuple[tuple[str, float], ...]
    units: tuple[Unit, ...]

    def __post_init__(self) -> None:
        _text(self.name)
        _text(self.source)
        if self.matcher not in ("exact", "ipsa_s1") or type(self.indicative) is not bool:
            raise GradeError("Invalid rule metadata")
        if self.matcher == "ipsa_s1" and not self.indicative:
            raise GradeError("The IPSA preset is indicative")
        if not self.weights or len(dict(self.weights)) != len(self.weights):
            raise GradeError("Missing or repeated assessment types")
        for key, value in self.weights:
            _text(key)
            number(value)
        if not self.units or len({u.code for u in self.units}) != len(self.units):
            raise GradeError("Missing or repeated units")
        codes: set[str] = set()
        for u in self.units:
            _text(u.code)
            _text(u.name)
            if not u.subjects or number(u.ects) == 0:
                raise GradeError("Units require subjects and positive credits")
            for m in u.subjects:
                _text(m.name)
                number(m.weight)
                if _text(m.code) in codes:
                    raise GradeError("Duplicate subject code")
                codes.add(m.code)

    def to_json(self) -> str:
        data = {**asdict(self), "weights": dict(self.weights), "schema": 1}
        return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n"

    @classmethod
    def from_json(cls, text: str) -> "Rules":
        try:
            data = json.loads(text, object_pairs_hook=_unique)
            if not isinstance(data, dict):
                raise GradeError("Expected a JSON object")
            fields = cast(dict[str, Any], data)
            schema = fields.pop("schema")
            if type(schema) is not int or schema != 1:
                raise GradeError("Unsupported grade rules version")
            units: list[Unit] = []
            for unit in fields.pop("units"):
                subjects = tuple(Subject(**m) for m in unit.pop("subjects"))
                units.append(Unit(subjects=subjects, **unit))
            return cls(units=tuple(units), weights=tuple(fields.pop("weights").items()), **fields)
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError) as exc:
            raise GradeError("Invalid grade rules JSON") from exc


def ipsa_s1() -> Rules:
    """Load the indicative Aéro 2 S1 preset without accessing the network."""
    return Rules.from_json(
        files("aerostudy.grades").joinpath("ipsa_s1.json").read_text(encoding="utf-8")
    )
