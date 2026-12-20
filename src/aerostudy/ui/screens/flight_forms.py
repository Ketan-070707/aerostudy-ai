"""Field definitions, unit conversions and display values for the flight lab."""

import math
import re
from dataclasses import dataclass

from aerostudy.aeronautics.curves import Curve, level_curves, polar_curve
from aerostudy.aeronautics.flight import AeronauticsError, checked_result, flight_point
from aerostudy.aeronautics.performance import Aircraft, Polar, balance, climb, level_flight, turn
from aerostudy.mathematics.units import UnitError, parse_si

EXAMPLE = {
    "altitude": "0",
    "speed": "65",
    "area": "16.2",
    "chord": "1.5",
    "cl": "0.28",
    "cd": "0.035",
    "mass": "1200",
    "clMax": "1.5",
    "cd0": "0.025",
    "k": "0.045",
    "efficiency": "0.8",
    "aspect": "8",
    "available": "100",
    "bank": "60",
    "cg": "25",
    "neutral": "35",
    "cmFocus": "0.02",
}
_NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:[.,][0-9]*)?|[.,][0-9]+)(?:[eE][+-]?[0-9]+)?")


_FLIGHT = ("altitude", "speed", "mass", "area", "clMax")
INPUTS = {
    "point": ("altitude", "speed", "area", "chord", "cl", "cd"),
    "polar": ("cl", "cd0"),
    "level": (*_FLIGHT, "cd0"),
    "climb": (*_FLIGHT, "available", "cd0"),
    "turn": (*_FLIGHT, "bank"),
    "balance": (*_FLIGHT, "chord", "cg", "neutral", "cmFocus"),
}
OUTPUTS = {
    "polar": ("polarCd", "polarK", "polarRatio", "induced", "baseDrag", "polarCl"),
    "level": (
        "stall",
        "bestSpeed",
        "bestRatio",
        "reqCl",
        "polarCd",
        "polarK",
        "thrust",
        "power",
        "ratio",
    ),
    "climb": ("vertical", "gradient", "angle", "power", "useful", "excess"),
    "turn": ("load", "radius", "turnStall", "reqCl", "bankAbs", "straightStall"),
    "balance": ("margin", "moment", "correction", "cmCg", "trimCg", "reqCl"),
}

type Metric = tuple[float, str, int] | str


@dataclass(frozen=True)
class Performance:
    values: dict[str, Metric]
    note: str = "aero.updated"
    curves: tuple[Curve, ...] = ()


def quantity(text: str, unit: str, error: str) -> float:
    """Bare numbers use the SI unit printed next to the field."""
    number = _NUMBER.match(text)
    if len(text) > 128 or not number:
        raise AeronauticsError("Invalid numeric input", message_key=error)
    if number.end() == len(text):
        value = float(text.replace(",", "."))
    elif not unit:
        raise AeronauticsError("Expected a coefficient", message_key=error)
    else:
        try:
            value = parse_si(text, unit)
        except UnitError as exc:
            raise AeronauticsError("Invalid quantity", message_key=error) from exc
    # A nonzero mantissa must never be treated as zero airspeed or zero drag.
    if value == 0 and re.search("[1-9]", number.group().lower().partition("e")[0]):
        raise AeronauticsError("Quantity underflow")
    return value


def _scalar(value: str) -> float:
    return quantity(value, "", "aero.badScalar")


def _polar(fields: dict[str, str]) -> Polar:
    cd0 = _scalar(fields["cd0"])
    if "k" in fields:
        return Polar(cd0, _scalar(fields["k"]))
    return Polar.from_geometry(cd0, _scalar(fields["efficiency"]), _scalar(fields["aspect"]))


def _with_default(text: str, suffix: str, si: str, error: str) -> float:
    if _NUMBER.fullmatch(text):
        text += " " + suffix
    return quantity(text, si, error)


def _station(text: str) -> float:
    return _scalar(text.removesuffix("%").strip()) / 100


def evaluate(mode: str, fields: dict[str, str]) -> Performance:
    """Calculate from the visible fields only. Angles and power have explicit display units."""
    if mode == "polar":
        polar = _polar(fields)
        cl = _scalar(fields["cl"])
        cd = polar.drag_coefficient(cl)
        return Performance(
            {
                "polarCd": (cd, "", 5),
                "polarK": (polar.k, "", 5),
                "polarRatio": (checked_result(cl / cd, nonzero=cl != 0), "", 2),
                "induced": (checked_result(polar.k * cl * cl, nonzero=cl != 0), "", 5),
                "baseDrag": (polar.cd0, "", 5),
                "polarCl": (cl, "", 3),
            },
            curves=(polar_curve(polar, cl),),
        )
    point = flight_point(
        altitude_m=quantity(fields["altitude"], "m", "aero.invalidAltitude"),
        speed_m_s=quantity(fields["speed"], "m/s", "aero.invalidSpeed"),
    )
    aircraft = Aircraft(
        quantity(fields["mass"], "kg", "aero.invalidMass"),
        quantity(fields["area"], "m²", "aero.invalidArea"),
        _scalar(fields["clMax"]),
    )
    if mode == "level":
        polar = _polar(fields)
        level = level_flight(point, aircraft, polar)
        return Performance(
            {
                "stall": (level.stall_m_s, "m/s", 2),
                "bestSpeed": (level.best_speed_m_s, "m/s", 2),
                "bestRatio": (level.best_ratio, "", 2),
                "reqCl": (level.cl, "", 5),
                "polarCd": (level.cd, "", 5),
                "polarK": (polar.k, "", 5),
                "thrust": (level.thrust_n, "N", 2),
                "power": (level.power_w / 1000, "kW", 2),
                "ratio": (level.ratio, "", 2),
            },
            "aero.limited" if level.limited_by_stall else "aero.updated",
            level_curves(point, aircraft, polar),
        )
    if mode == "climb":
        available = _with_default(fields["available"], "kW", "W", "aero.invalidPower")
        path = climb(point, aircraft, _polar(fields), available)
        return Performance(
            {
                "vertical": (path.vertical_m_s, "m/s", 2),
                "angle": (math.degrees(path.angle_rad), "°", 2),
                "gradient": (100 * path.gradient, "%", 2),
                "power": (path.required_w / 1000, "kW", 2),
                "useful": (available / 1000, "kW", 2),
                "excess": (path.excess_w / 1000, "kW", 2),
            },
            "aero.ascending"
            if path.vertical_m_s > 0
            else "aero.descending"
            if path.vertical_m_s < 0
            else "aero.constant",
        )
    if mode == "turn":
        bank = _with_default(fields["bank"], "°", "rad", "aero.invalidBank")
        arc = turn(point, aircraft, bank)
        return Performance(
            {
                "load": (arc.load_factor, "", 2),
                "radius": (arc.radius_m, "m", 2) if arc.radius_m is not None else "aero.straight",
                "turnStall": (arc.stall_m_s, "m/s", 2),
                "reqCl": (arc.cl, "", 5),
                "bankAbs": (math.degrees(abs(bank)), "°", 2),
                "straightStall": (aircraft.speed_for_lift(point, aircraft.cl_max), "m/s", 2),
            }
        )
    if mode != "balance":
        raise ValueError("Unknown performance mode")
    pitch = balance(
        point,
        aircraft,
        quantity(fields["chord"], "m", "aero.invalidChord"),
        _station(fields["cg"]),
        _station(fields["neutral"]),
        _scalar(fields["cmFocus"]),
    )
    note = "aero.neutralMargin"
    if pitch.margin != 0:
        note = "aero.stable" if pitch.margin > 0 else "aero.unstable"
    return Performance(
        {
            "margin": (pitch.margin * 100, "%", 2),
            "cmCg": (pitch.cm_cg, "", 5),
            "moment": (pitch.moment_nm, "N·m", 2),
            "correction": (pitch.correction_nm, "N·m", 2),
            "trimCg": (checked_result(pitch.trim_cg * 100), "%", 3)
            if 0 <= pitch.trim_cg <= 1
            else "aero.outside",
            "reqCl": (pitch.cl, "", 5),
        },
        note,
    )
