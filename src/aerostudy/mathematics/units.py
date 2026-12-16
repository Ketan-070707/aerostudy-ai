"""Scalar quantities for the labs. Only known symbols reach Pint, never user expressions."""

import math
import re
from functools import cache
from typing import Any

from aerostudy.core.errors import AeroStudyError

# Each group starts with the SI symbol expected by the engines.
GROUPS = (
    ("m", "km", "cm", "mm", "ft"),
    ("m²", "cm²", "mm²"),
    ("m³", "L"),
    ("m/s", "km/h", "kt"),
    ("m/s²",),
    ("s", "ms", "min", "h"),
    ("kg", "g"),
    ("kg/m³",),
    ("N", "kN"),
    ("N·m", "kN·m"),
    ("Pa", "hPa", "kPa", "MPa", "GPa", "bar"),
    ("K", "°C"),
    ("rad", "°"),
    ("V", "mV"),
    ("A", "mA"),
    ("Ω", "kΩ", "MΩ"),
    ("F", "µF", "nF", "pF"),
    ("H", "mH"),
    ("Hz", "kHz", "MHz"),
    ("W", "kW"),
)
_SI = {symbol: group[0] for group in GROUPS for symbol in group}
_NAMES = {"kt": "knot", "°": "degree", "°C": "degC"}
_SCALAR = re.compile(r"([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?)\s*(\S+)")


class UnitError(AeroStudyError):
    default_message_key = "science.invalid"


@cache
def _registry() -> Any:
    from pint import UnitRegistry

    return UnitRegistry()


def convert(value: float, source: str, target: str) -> float:
    """Convert between compatible lab units. Physical bounds belong to each engine."""
    if not math.isfinite(value) or source not in _SI or _SI[source] != _SI.get(target):
        raise UnitError("Unknown or incompatible units, or non-finite scalar")
    quantity = _registry().Quantity(value, _NAMES.get(source, source))
    result = float(quantity.to(_NAMES.get(target, target)).magnitude)
    if not math.isfinite(result):
        raise UnitError("Conversion overflow")
    return result


def parse_si(text: str, si_unit: str) -> float:
    """Parse one decimal or scientific scalar with an explicit unit."""
    match = _SCALAR.fullmatch(text.strip()) if len(text) <= 128 else None
    if not match or _SI.get(si_unit) != si_unit:
        raise UnitError("Expected a number with a unit and a supported SI destination")
    return convert(float(match[1].replace(",", ".")), match[2], si_unit)
