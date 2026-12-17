"""Planar horizontal rigid beam, point loads and piecewise constant transverse loads.

SI coordinates (m), +x right, +y up, +couple counterclockwise (N·m).
Cut convention: N = -ΣFx on the left (tension positive), T = ΣFy on the
left, dM/dx = T with positive sagging. A couple C causes a jump -C in M.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

from aerostudy.core.errors import AeroStudyError
from aerostudy.mechanics.statics import ZERO, Torsor, equilibrium, vec


class BeamError(AeroStudyError):
    default_message_key = "beam.invalid"


@dataclass(frozen=True)
class Support:
    x: float
    kind: Literal["pin", "roller", "fixed"]


@dataclass(frozen=True)
class Load:
    x: float
    fx: float = 0
    fy: float = 0
    couple: float = 0


@dataclass(frozen=True)
class Uniform:
    start: float
    end: float
    q: float  # N/m, positive upward


@dataclass(frozen=True)
class Sample:
    x: float
    n: float
    t: float
    m: float


@dataclass(frozen=True)
class Beam:
    reactions: tuple[Load, ...]
    samples: tuple[Sample, ...]

    def peak(self, key: Literal["n", "t", "m"]) -> tuple[float, float]:
        """Signed absolute extremum and first position, including both limits at jumps."""
        sample = max(self.samples, key=lambda s: abs(getattr(s, key)))
        return getattr(sample, key), sample.x


def _value(x: float) -> Fraction:
    if x and not 1e-12 <= abs(x) <= 1e12:
        raise BeamError("Non-finite or out-of-range value")
    return Fraction(str(x))


def _restraints(supports: Sequence[Support]) -> list[Torsor]:
    columns: list[Torsor] = []
    horizontal = False
    fixed = False
    positions: set[float] = set()
    for support in supports:
        a = vec(support.x)
        positions.add(support.x)
        if support.kind != "roller":
            horizontal = True
            columns.append(Torsor(a, vec(1)))
        columns.append(Torsor(a, vec(0, 1)))
        if support.kind == "fixed":
            fixed = True
            columns.append(Torsor(a, ZERO, vec(0, 0, 1)))
    # Vertical forces at distinct positions span Fy and Mz. All horizontal
    # reactions share one line of action. A clamp provides its own couple.
    rank = 3 if fixed else int(horizontal) + min(2, len(positions))
    degree = len(columns) - rank
    if rank < 3:
        raise BeamError("Unrestrained motion", message_key="beam.unstable", degree=degree)
    if degree:
        raise BeamError("Redundant restraints", message_key="beam.redundant", degree=degree)
    return columns


def solve(
    length: float,
    supports: Sequence[Support],
    loads: Sequence[Load],
    uniform: Sequence[Uniform] = (),
) -> Beam:
    end = _value(length)
    if end <= 0:
        raise BeamError("Non-positive length")
    for support in supports:
        if support.kind not in ("pin", "roller", "fixed") or not 0 <= _value(support.x) <= end:
            raise BeamError("Invalid support")
    columns = _restraints(supports)
    actions: list[Torsor] = []
    changes: dict[Fraction, Fraction] = {Fraction(): Fraction(), end: Fraction()}
    for force in loads:
        x = _value(force.x)
        if not 0 <= x <= end:
            raise BeamError("Load outside beam")
        actions.append(
            Torsor(vec(x), vec(_value(force.fx), _value(force.fy)), vec(0, 0, _value(force.couple)))
        )
    jumps = list(actions)
    for line in uniform:
        a, b, q = _value(line.start), _value(line.end), _value(line.q)
        if not 0 <= a < b <= end:
            raise BeamError("Invalid distribution interval")
        changes[a] = changes.get(a, Fraction()) + q
        changes[b] = changes.get(b, Fraction()) - q
        actions.append(Torsor(vec((a + b) / 2), vec(0, (b - a) * q)))

    values = iter(equilibrium(actions, columns).values)
    reactions: list[Load] = []
    for support in supports:
        fx = next(values) if support.kind != "roller" else Fraction()
        fy = next(values)
        c = next(values) if support.kind == "fixed" else Fraction()
        reactions.append(Load(support.x, float(fx), float(fy), float(c)))
        jumps.append(Torsor(vec(support.x), vec(fx, fy), vec(0, 0, c)))
    return Beam(tuple(reactions), _integrate(jumps, changes))


def _integrate(jumps: list[Torsor], changes: dict[Fraction, Fraction]) -> tuple[Sample, ...]:
    by_x: dict[Fraction, Torsor] = {}
    for action in jumps:
        x = action.point[0]
        by_x[x] = by_x.get(x, Torsor(action.point, ZERO)) + action

    a = n = t = m = q = Fraction()
    samples: list[Sample] = []
    for b in sorted(by_x.keys() | changes.keys()):
        width = b - a
        steps = {width}
        if q and width:
            # A quadratic moment reaches an interior extremum only at zero shear.
            steps.update(width * i / 40 for i in range(1, 40))
            if 0 < -t / q < width:
                steps.add(-t / q)
        for h in sorted(steps):
            samples.append(
                Sample(float(a + h), float(n), float(t + q * h), float(m + t * h + q * h * h / 2))
            )
        m += t * width + q * width * width / 2
        t += q * width
        q += changes.get(b, Fraction())
        if b in by_x:
            load = by_x[b]
            n -= load.resultant[0]
            t += load.resultant[1]
            m -= load.moment[2]
            samples.append(Sample(float(b), float(n), float(t), float(m)))
        a = b
    return tuple(samples)
