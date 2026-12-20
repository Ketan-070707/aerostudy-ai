"""Rigid-body torsors in one right-handed Cartesian frame, SI units.

Positions in m. Use force (N) with moment (N·m), or angular velocity (rad/s)
with velocity (m/s). The caller must add only like torsors. Statics uses
exact rational arithmetic on the supplied decimal data, without load tolerances.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction

from aerostudy.core.errors import AeroStudyError

type Vector = tuple[Fraction, Fraction, Fraction]
type Scalar = float | Fraction


class StaticsError(AeroStudyError):
    default_message_key = "mech.invalid"


def vec(x: Scalar = 0, y: Scalar = 0, z: Scalar = 0) -> Vector:
    try:
        return Fraction(str(x)), Fraction(str(y)), Fraction(str(z))
    except ValueError as exc:
        raise StaticsError("Non-finite component") from exc


ZERO = vec()


def _add(a: Vector, b: Vector) -> Vector:
    return a[0] + b[0], a[1] + b[1], a[2] + b[2]


def _dot(a: Vector, b: Vector) -> Fraction:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vector, b: Vector) -> Vector:
    x, y, z = a
    u, v, w = b
    return y * w - z * v, z * u - x * w, x * v - y * u


@dataclass(frozen=True)
class Torsor:
    point: Vector
    resultant: Vector
    moment: Vector = ZERO

    def at(self, point: Vector) -> "Torsor":
        x, y, z = point
        arm = _add(self.point, (-x, -y, -z))
        return Torsor(point, self.resultant, _add(self.moment, _cross(arm, self.resultant)))

    def __add__(self, other: "Torsor") -> "Torsor":
        return Torsor(
            self.point,
            _add(self.resultant, other.resultant),
            _add(self.moment, other.at(self.point).moment),
        )

    @property
    def automoment(self) -> Fraction:
        return _dot(self.resultant, self.moment)

    def comoment(self, other: "Torsor") -> Fraction:
        return _dot(self.resultant, other.at(self.point).moment) + _dot(
            self.moment, other.resultant
        )

    def components(self) -> tuple[Fraction, ...]:
        return (*self.resultant, *self.moment)


@dataclass(frozen=True)
class Equilibrium:
    residual: Torsor
    values: tuple[Fraction, ...] = ()

    @property
    def balanced(self) -> bool:
        return not any(self.residual.components())


def equilibrium(loads: Sequence[Torsor], unknowns: Sequence[Torsor] = ()) -> Equilibrium:
    """Check at the origin or solve for amplitudes of unit reaction torsors.

    The six balance equations can be redundant. Require consistency and full
    column rank, not necessarily six unknowns (e.g. planar loading).
    """
    if not loads and not unknowns:
        raise StaticsError("No actions", message_key="mech.empty")
    total = sum(loads, Torsor(ZERO, ZERO))
    if not unknowns:
        return Equilibrium(total)

    columns = [action.at(ZERO).components() for action in unknowns]
    rows = [[col[i] for col in columns] + [-v] for i, v in enumerate(total.components())]
    rank = 0
    for j in range(len(columns)):
        pivot = next((i for i in range(rank, 6) if rows[i][j]), None)
        if pivot is None:
            continue
        rows[pivot], rows[rank] = rows[rank], rows[pivot]
        divisor = rows[rank][j]
        rows[rank] = [v / divisor for v in rows[rank]]
        for i, row in enumerate(rows):
            if i != rank and row[j]:
                rows[i] = [a - row[j] * b for a, b in zip(row, rows[rank], strict=True)]
        rank += 1
    if any(row[-1] for row in rows[rank:]):
        raise StaticsError("Inconsistent balance", message_key="mech.incompatible")
    if rank < len(columns):
        raise StaticsError("Nonunique reactions", message_key="mech.dependent")
    values = tuple(row[-1] for row in rows[:rank])
    # Rebuild the six residuals from the original actions, before elimination.
    for action, amplitude in zip(unknowns, values, strict=True):
        x, y, z = action.resultant
        u, v, w = action.moment
        total += Torsor(
            action.point,
            (amplitude * x, amplitude * y, amplitude * z),
            (amplitude * u, amplitude * v, amplitude * w),
        )
    return Equilibrium(total, values)
