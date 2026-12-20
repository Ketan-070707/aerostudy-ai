"""Map lab vectors and unknown Cartesian components to SI torsors."""

import re
from fractions import Fraction

from aerostudy.mathematics.units import UnitError, parse_si
from aerostudy.mechanics.statics import ZERO, StaticsError, Torsor, Vector, equilibrium, vec

type Row = tuple[str, str, str]
MODES = ("forces", "velocity", "power", "pfs")
EMPTY = "0; 0; 0"
_LOAD = ("2; 0; 0", "0; -10 kN; 0", EMPTY)
_SPIN = (EMPTY, "0; 0; 1", "0; 1; 0")
EXAMPLES: dict[str, tuple[str, list[Row]]] = {
    "forces": (EMPTY, [_LOAD, (EMPTY, "0; 5 kN; 0", "0; 0; 1 kN·m")]),
    "velocity": ("2; 0; 0", [_SPIN, (EMPTY, EMPTY, "1; 0; 0")]),
    "power": (EMPTY, [_LOAD, _SPIN]),
    "pfs": (EMPTY, [_LOAD, (EMPTY, "?; ?; 0", EMPTY), ("4; 0; 0", "0; ?; 0", EMPTY)]),
}
_NUMBER = re.compile(r"([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d{1,2})?)\s*([^\d\s.,].*)?")


def scalar_si(text: str, unit: str, default: str = "") -> Fraction:
    match = _NUMBER.fullmatch(text.strip())
    if not match or len(text) > 64:
        raise StaticsError("Invalid scalar")
    value = Fraction(match[1].replace(",", "."))
    symbol = match[2] or default
    if symbol and symbol != unit:
        try:
            # Recover exact ratios for the supported lengths, speeds and loads.
            value *= Fraction(parse_si("1 " + symbol, unit)).limit_denominator(1_000_000)
        except UnitError as exc:
            raise StaticsError("Incompatible units") from exc
    if value and not Fraction(1, 10**12) <= abs(value) <= 10**12:
        raise StaticsError("Scalar outside range")
    return value


def _vector(text: str, unit: str, unknown: list[int] | None = None) -> Vector:
    parts = text.split(";")
    if len(parts) != 3:
        raise StaticsError("Expected three components")
    values: list[Fraction] = []
    for i, part in enumerate(parts):
        if unknown is not None and part.strip() == "?":
            unknown.append(i)
            values.append(Fraction())
        else:
            values.append(scalar_si(part, unit))
    return values[0], values[1], values[2]


def calculate(mode: str, rows: list[Row], target: str, french: bool) -> tuple[str, str]:
    def number(x: Fraction) -> str:
        s = f"{float(x):.9g}"
        return s.replace(".", ",") if french else s

    def show(v: Vector) -> str:
        return "(" + " ; ".join(map(number, v)) + ")"

    actions: list[Torsor] = []
    reactions: list[Torsor] = []
    names: list[tuple[str, str]] = []
    for i, (p, r, m) in enumerate(rows, 1):
        a = _vector(p, "m")
        twist = mode == "velocity" or (mode == "power" and i == 2)
        units = ("rad/s", "m/s") if twist else ("N", "N·m")
        pair: list[Vector] = []
        for j, field in enumerate((r, m)):
            missing: list[int] = []
            pair.append(_vector(field, units[j], missing if mode == "pfs" else None))
            for axis in missing:
                basis = (vec(1), vec(0, 1), vec(0, 0, 1))[axis]
                reactions.append(Torsor(a, ZERO, basis) if j else Torsor(a, basis))
                names.append((f"{'M' if j else 'F'}{i}{'xyz'[axis]}", units[j]))
        actions.append(Torsor(a, pair[0], pair[1]))

    lines: list[str] = []
    if mode == "pfs":
        eq = equilibrium(actions, reactions)
        for (name, unit), val in zip(names, eq.values, strict=True):
            lines.append(f"{name} = {number(val)} {unit}")
        lines.extend(
            [f"ΣF = {show(eq.residual.resultant)} N", f"ΣM(O) = {show(eq.residual.moment)} N·m"]
        )
        return ("balanced" if eq.balanced else "unbalanced"), "\n".join(lines)

    b = _vector(target, "m")
    first, second = (t.at(b) for t in actions)
    lines.append(f"B = {show(b)} m")

    def describe(t: Torsor, index: str, kinematic: bool) -> str:
        if kinematic:
            return f"Ω{index} = {show(t.resultant)} rad/s\nV{index} = {show(t.moment)} m/s"
        return f"R{index} = {show(t.resultant)} N\nM{index} = {show(t.moment)} N·m"

    moving = mode == "velocity"
    lines.extend([describe(first, "₁", moving), describe(second, "₂", moving or mode == "power")])
    product = number(first.comoment(second))
    if mode == "power":
        lines.append(f"P = {product} W")
    else:
        unit = "m/s²" if moving else "N²·m"
        lines.extend(
            [
                describe(first + second, "Σ", moving),
                f"A₁ = {number(first.automoment)} {unit}",
                f"A₂ = {number(second.automoment)} {unit}",
                f"C₁₂ = {product} {unit}",
            ]
        )
    return "done", "\n".join(lines)
