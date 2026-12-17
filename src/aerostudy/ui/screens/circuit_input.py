"""Parse the text format shared by the grid and the two steady-state labs."""

import re
from collections.abc import Callable

from aerostudy.electronics.ac import AC, analyze
from aerostudy.electronics.dc import Branch, CircuitError, OperatingPoint, solve
from aerostudy.electronics.diodes import bias
from aerostudy.mathematics.units import UnitError, parse_si

UNITS = {"R": "Ω", "I": "A", "V": "V", "C": "F", "L": "H"}
NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
EXAMPLE = "V1 in 0 12 V\nR1 in out 1 kΩ\nR2 out 0 2 kΩ"


AC_EXAMPLE = "V1 in 0 1 V\nR1 in out 1 kΩ\nC1 out 0 1 µF"
type Analysis = tuple[list[Branch], OperatingPoint | AC]


def parse_netlist(text: str, angles: dict[str, float] | None = None) -> list[Branch]:
    if len(text) > 8192:
        raise CircuitError("Netlist too long")
    parts: list[Branch] = []
    for i, line in enumerate(text.splitlines(), 1):
        tokens = line.split(maxsplit=3)
        if not tokens:
            continue
        try:
            name, a, b, *rest = tokens
            kind = name[0].upper()
            if kind == "W" and not rest:
                value = 0.0
            else:
                unit = "V" if kind in ("D", "Z") and angles is None else UNITS[kind]
                (raw,) = rest
                if angles is not None and "@" in raw:
                    raw, angle = raw.split("@")
                    angles[name] = float(angle.strip().replace(",", "."))
                raw = raw.strip()
                value = (
                    float(raw.replace(",", ".")) if NUMBER.fullmatch(raw) else parse_si(raw, unit)
                )
        except (UnitError, KeyError, ValueError) as exc:
            raise CircuitError("Invalid netlist line", message_key="dc.line", line=i) from exc
        parts.append(Branch(name, a, b, value))
    return parts


def calculate(
    text: str, output: str, frequency: str | None = None, check: Callable[[], None] | None = None
) -> Analysis:
    angles: dict[str, float] = {}
    parts = parse_netlist(text, angles if frequency is not None else None)
    nodes = output.split()
    if nodes and len(nodes) != 2:
        raise CircuitError("Expected two output nodes", message_key="dc.port")
    port = (nodes[0], nodes[1]) if nodes else None
    if frequency is None:
        if any(p.kind in ("D", "Z") for p in parts):
            if port:
                raise CircuitError("Nonlinear output", message_key="diode.port")
            return parts, bias(parts, check)
        return parts, solve(parts, port)
    try:
        hz = (
            float(frequency.replace(",", "."))
            if NUMBER.fullmatch(frequency)
            else parse_si(frequency, "Hz")
        )
    except (UnitError, ValueError) as exc:
        raise CircuitError("Invalid frequency", message_key="ac.frequencyError") from exc
    return parts, analyze(parts, hz, port, angles)
