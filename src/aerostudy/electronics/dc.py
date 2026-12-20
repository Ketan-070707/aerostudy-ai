"""Exact modified nodal analysis for small linear steady-state DC networks.

Node 0 is ground. Voltages and currents point from a to b (passive sign
convention). Positive power is absorbed. Capacitors open, inductors short.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from aerostudy.core.errors import AeroStudyError


class CircuitError(AeroStudyError):
    default_message_key = "dc.invalid"


@dataclass(frozen=True)
class Branch:
    """R in ohms, V in volts, I in amperes, C in farads, L in henries, W wire."""

    name: str
    a: str
    b: str
    value: float

    @property
    def kind(self) -> str:
        return self.name[:1].upper()


@dataclass(frozen=True)
class Equivalent:
    voltage: float
    resistance: float
    norton: float | None


@dataclass(frozen=True)
class OperatingPoint:
    volts: dict[str, float]
    amps: dict[str, float]
    watts: dict[str, float]
    port: Equivalent | None
    drops: dict[str, float]


def validate(parts: Sequence[Branch], *, ac: bool = False) -> list[str]:
    if not 1 <= len(parts) <= 32 or len({p.name for p in parts}) != len(parts):
        raise CircuitError("Invalid count or duplicate branch name")
    nodes = sorted({n for p in parts for n in (p.a, p.b)})
    for p in parts:
        if (
            not re.fullmatch(r"[RVICLWrviclw][a-zA-Z0-9_]{0,15}", p.name)
            or not isfinite(p.value)
            or (p.value and not 1e-12 <= abs(p.value) <= 1e12)
            or (p.kind in "RCL" and p.value <= 0)
            or (p.kind == "W" and p.value != 0)
        ):
            raise CircuitError("Invalid branch")
    if any(not re.fullmatch(r"[A-Za-z0-9_]{1,16}", n) for n in nodes):
        raise CircuitError("Invalid node")
    if "0" not in nodes:
        raise CircuitError("Missing voltage reference", message_key="dc.ground")
    # Contract all ideal shorts first. Voltage constraints must form a forest.
    groups = {n: n for n in nodes}

    def join(p: Branch) -> None:
        a, b = groups[p.a], groups[p.b]
        if a == b:
            raise CircuitError("Dependent ideal voltage constraints", message_key="dc.loop")
        for node in nodes:
            if groups[node] == b:
                groups[node] = a

    for p in parts:
        if p.kind in ("W" if ac else "LW"):
            join(p)
    sources = [p for p in parts if p.kind == "V"]
    if any(groups[p.a] == groups[p.b] for p in sources):
        raise CircuitError("Shorted ideal source", message_key="dc.short")
    for p in sources:
        join(p)
    for p in parts:
        if p.kind in ("RLC" if ac else "R") and groups[p.a] != groups[p.b]:
            join(p)
    if len(set(groups.values())) != 1:
        raise CircuitError("Floating potential", message_key="ac.floating" if ac else "dc.floating")
    return [n for n in nodes if n != "0"]


def _reduce(rows: list[list[Fraction]]) -> None:
    """Eliminate once for both independent-source and 1 A test responses."""
    size = len(rows)
    for j in range(size):
        pivot = next((i for i in range(j, size) if rows[i][j]), None)
        if pivot is None:
            raise CircuitError("Singular system", message_key="dc.floating")
        rows[j], rows[pivot] = rows[pivot], rows[j]
        scale = rows[j][j]
        rows[j] = [x / scale for x in rows[j]]
        for i, row in enumerate(rows):
            factor = row[j]
            if i != j and factor:
                rows[i] = [x - factor * y for x, y in zip(row, rows[j], strict=True)]


def solve(parts: Sequence[Branch], port: tuple[str, str] | None = None) -> OperatingPoint:
    """Vth is open-port voltage. Rth uses a 1 A injection with independent sources off."""
    nodes = validate(parts)
    indices = {node: i for i, node in enumerate(nodes)}
    extra = {p.name: i for i, p in enumerate((p for p in parts if p.kind in "VLW"), len(nodes))}
    size = len(nodes) + len(extra)
    rows = [[Fraction() for _ in range(size + 2)] for _ in range(size)]
    for p in parts:
        value = Fraction(str(p.value))
        ends = [(indices[n], s) for n, s in ((p.a, 1), (p.b, -1)) if n != "0"]
        if p.kind == "R":
            for i, si in ends:
                for j, sj in ends:
                    rows[i][j] += si * sj / value
        elif p.kind == "I":
            for i, si in ends:
                rows[i][-2] -= si * value
        elif p.name in extra:
            k = extra[p.name]
            for i, si in ends:
                rows[i][k] += si
                rows[k][i] += si
            if p.kind == "V":
                rows[k][-2] = value
    if port:
        if port[0] == port[1] or any(n != "0" and n not in indices for n in port):
            raise CircuitError("Invalid output nodes", message_key="dc.port")
        for n, s in zip(port, (1, -1), strict=True):
            if n != "0":
                rows[indices[n]][-1] += s
    _reduce(rows)
    potential = {"0": Fraction(), **{n: rows[i][-2] for n, i in indices.items()}}
    equivalent = None
    if port:
        a, b = port
        test = {"0": Fraction(), **{n: rows[i][-1] for n, i in indices.items()}}
        voltage = potential[a] - potential[b]
        resistance = test[a] - test[b]
        equivalent = Equivalent(
            float(voltage), float(resistance), float(voltage / resistance) if resistance else None
        )
    amps: dict[str, float] = {}
    watts: dict[str, float] = {}
    drops: dict[str, float] = {}
    for p in parts:
        drop = potential[p.a] - potential[p.b]
        if p.kind == "R":
            current = drop / Fraction(str(p.value))
        elif p.kind == "I":
            current = Fraction(str(p.value))
        elif p.kind == "C":
            current = Fraction()
        else:
            current = rows[extra[p.name]][-2]
        drops[p.name] = float(drop)
        amps[p.name] = float(current)
        watts[p.name] = float(current * drop)
    return OperatingPoint(
        {n: float(v) for n, v in potential.items()}, amps, watts, equivalent, drops
    )
