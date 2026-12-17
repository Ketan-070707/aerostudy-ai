"""Seeded, single-answer exercises. Use the same solvers and unit parser as the labs."""

import math
from dataclasses import dataclass
from importlib import import_module
from random import Random
from typing import Any

from aerostudy.aeronautics.flight import flight_point, isa
from aerostudy.electronics import dc
from aerostudy.mathematics import algebra, calculus
from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.units import UnitError, parse_si
from aerostudy.mechanics import beam
from aerostudy.mechanics.statics import Torsor, vec

TOPICS = (
    "moment",
    "transport",
    "beam",
    "isa",
    "lift",
    "divider",
    "mna",
    "derivative",
    "integral",
    "system",
    "rotation",
)


@dataclass(frozen=True)
class Exercise:
    topic: str
    params: dict[str, int | float]
    value: float | str
    unit: str = ""
    trap: float | None = None
    error: str = "wrong"

    @property
    def answer(self) -> str:
        if isinstance(self.value, str):
            return self.value
        return f"{self.value:.10g} {self.unit}".strip()


def generate(topic: str, seed: int) -> Exercise:
    rng = Random(seed)
    n = rng.randint
    if topic in ("moment", "transport"):
        a, b = n(2, 8), n(10, 80)
        c = n(10, 50) if topic == "transport" else 0
        moment = Torsor(vec(a), vec(0, b), vec(0, 0, c)).at(vec()).moment[2]
        return Exercise(
            topic,
            dict(a=a, b=b, c=c),
            float(moment),
            "N·m",
            a * b if c else None,
            "omit" if c else "wrong",
        )
    if topic == "beam":
        a = n(5, 12)
        b, c = n(1, (a - 1) // 2), n(2, 20) * 100
        solution = beam.solve(
            a, [beam.Support(0, "pin"), beam.Support(a, "roller")], [beam.Load(b, fy=-c)]
        )
        return Exercise(
            topic, dict(a=a, b=b, c=c), solution.reactions[1].fy, "N", c * (a - b) / a, "arm"
        )
    if topic == "isa":
        a = n(1, 19) * 500
        temperature = isa(a).temperature_k
        return Exercise(topic, dict(a=a), temperature, "K", temperature - 273.15, "kelvin")
    if topic == "lift":
        a, b, c = n(35, 90), n(12, 40), n(4, 12) / 10
        point = flight_point(altitude_m=0, speed_m_s=a)
        lift = point.forces(area_m2=b, cl=c, cd=0).lift_n
        return Exercise(
            topic,
            dict(a=a, b=b, c=c, rho=round(point.air.density_kg_m3, 7)),
            lift,
            "N",
            2 * lift,
            "half",
        )
    if topic in ("divider", "mna"):
        a, b, c = n(5, 24), n(1, 5) * 100, n(6, 15) * 100
        d = n(1, 9) if topic == "mna" else 0
        parts = [
            dc.Branch("V1", "in", "0", a),
            dc.Branch("R1", "in", "out", b),
            dc.Branch("R2", "out", "0", c),
        ]
        if d:
            parts.append(dc.Branch("I1", "0", "out", d / 1000))
        v = dc.solve(parts).volts["out"]
        return Exercise(
            topic,
            dict(a=a, b=b, c=c, d=d),
            v,
            "V",
            a * c / (b + c) if d else a * b / (b + c),
            "omit" if d else "swap",
        )
    if topic == "derivative":
        a, b = n(2, 8), n(2, 20)
        result = calculus.calculate("derivative", f"{a}*x^2+{b}*x")
        return Exercise(topic, dict(a=a, b=b), result.exact)
    if topic == "integral":
        a, b = n(1, 12), n(2, 8)
        result = calculus.calculate("integral", f"{a}*x", "0", str(b))
        assert result.approximate is not None
        return Exercise(topic, dict(a=a, b=b), result.approximate, "", a * b * b, "half")
    if topic == "system":
        a, b = n(10, 20), n(1, 8)
        roots = algebra.solve(algebra.problem(f"x+y={a};x-y={b}"))
        assert isinstance(roots, algebra.Solution)
        from fractions import Fraction

        return Exercise(
            topic,
            dict(a=a, b=b),
            float(Fraction(roots.values[0].split("=")[1])),
            "",
            (a - b) / 2,
            "swap",
        )
    if topic == "rotation":
        a, b = n(2, 10), rng.choice((30, 60))
        theta = math.radians(b)
        return Exercise(
            topic, dict(a=a, b=b), a * math.cos(theta), "m", a * math.sin(theta), "trig"
        )
    raise ValueError(topic)


def grade(exercise: Exercise, response: str) -> str:
    if not response.strip() or len(response) > 128:
        return "invalid"
    expected = exercise.value
    if isinstance(expected, str):
        sp: Any = import_module("sympy")
        try:
            actual = calculus.symbolic(sp, response.strip(), "x")
            correct = calculus.symbolic(sp, expected, "x")
            return "correct" if sp.expand(actual - correct) == 0 else "wrong"
        except (ExpressionError, ArithmeticError, ValueError):
            return "invalid"
    try:
        value = (
            parse_si(response, exercise.unit)
            if exercise.unit
            else float(response.strip().replace(",", "."))
        )
    except UnitError:
        return "units"
    except ValueError:
        return "invalid"
    if not math.isfinite(value):
        return "invalid"

    def near(target: float) -> bool:
        return math.isclose(value, target, rel_tol=0.001, abs_tol=1e-8)

    if near(expected):
        return "correct"
    if near(-expected):
        return "sign"
    if exercise.trap is not None and near(exercise.trap):
        return exercise.error
    return "wrong"
