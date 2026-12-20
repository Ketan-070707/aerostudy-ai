"""Steady-flight teaching models (SPEC §8.7). SI, radians and dimensionless fractions.

Dry ISA, true airspeed, constant mass, fixed configuration and no wind. Aerodynamic
coefficients must apply at the point considered. No structural or propulsion limits
are inferred. The aircraft is represented by a single equivalent lifting surface.
"""

import math
from dataclasses import dataclass
from typing import Self

from aerostudy.aeronautics.flight import (
    GRAVITY_M_S2,
    AeronauticsError,
    FlightPoint,
    checked_result,
    finite_scalar,
)

MAX_PATH_RAD = math.radians(10)


def _positive(value: float, key: str) -> float:
    number = finite_scalar(value)
    if number <= 0:
        raise AeronauticsError("Expected a positive parameter", message_key=key)
    return checked_result(number)


@dataclass(frozen=True, slots=True)
class Polar:
    cd0: float
    k: float

    def __post_init__(self) -> None:
        _positive(self.cd0, "aero.badPolar")
        _positive(self.k, "aero.badPolar")

    @classmethod
    def from_geometry(cls, cd0: float, efficiency: float, aspect_ratio: float) -> Self:
        e = _positive(efficiency, "aero.badGeometry")
        aspect = _positive(aspect_ratio, "aero.badGeometry")
        if e > 1:
            raise AeronauticsError("Span efficiency above unity", message_key="aero.badGeometry")
        denominator = checked_result(math.pi * e * aspect, nonzero=True)
        return cls(cd0, checked_result(1 / denominator, nonzero=True))

    def drag_coefficient(self, cl: float) -> float:
        lift = finite_scalar(cl)
        return checked_result(self.cd0 + self.k * lift * lift)


@dataclass(frozen=True, slots=True)
class Aircraft:
    mass_kg: float
    area_m2: float
    cl_max: float

    def __post_init__(self) -> None:
        _positive(self.mass_kg, "aero.badMass")
        _positive(self.area_m2, "aero.badArea")
        _positive(self.cl_max, "aero.badClMax")

    @property
    def weight_n(self) -> float:
        return checked_result(self.mass_kg * GRAVITY_M_S2, nonzero=True)

    def speed_for_lift(self, point: FlightPoint, cl: float, load: float = 1) -> float:
        """Speed for L = load times weight at the given density."""
        coefficient = _positive(cl, "aero.badClMax")
        lift = checked_result(_positive(load, "aero.invalid") * self.weight_n, nonzero=True)
        scale = checked_result(
            0.5 * point.air.density_kg_m3 * self.area_m2 * coefficient, nonzero=True
        )
        return math.sqrt(checked_result(lift / scale, nonzero=True))

    def required_cl(self, point: FlightPoint, load: float = 1) -> float:
        """Reject flight below stall, allowing the computed boundary itself."""
        stall = self.speed_for_lift(point, self.cl_max, load)
        if point.speed_m_s < stall:
            raise AeronauticsError("Lift exceeds CL max", message_key="aero.stalled")
        scale = checked_result(point.dynamic_pressure_pa * self.area_m2, nonzero=True)
        return checked_result(load * self.weight_n / scale, nonzero=True)


@dataclass(frozen=True, slots=True)
class LevelFlight:
    cl: float
    cd: float
    ratio: float
    thrust_n: float
    power_w: float
    stall_m_s: float
    best_speed_m_s: float
    best_ratio: float
    limited_by_stall: bool


def level_flight(point: FlightPoint, aircraft: Aircraft, polar: Polar) -> LevelFlight:
    """Unaccelerated level flight with thrust parallel to the velocity vector."""
    cl = aircraft.required_cl(point)
    cd = polar.drag_coefficient(cl)
    thrust = point.forces(area_m2=aircraft.area_m2, cl=cl, cd=cd).drag_n
    # At maximum L/D, induced and parasite drag are equal unless CL max intervenes.
    optimum = math.sqrt(checked_result(polar.cd0 / polar.k, nonzero=True))
    best_cl = min(optimum, aircraft.cl_max)
    return LevelFlight(
        cl=cl,
        cd=cd,
        ratio=checked_result(cl / cd, nonzero=True),
        thrust_n=thrust,
        power_w=checked_result(thrust * point.speed_m_s, nonzero=True),
        stall_m_s=aircraft.speed_for_lift(point, aircraft.cl_max),
        best_speed_m_s=aircraft.speed_for_lift(point, best_cl),
        best_ratio=checked_result(best_cl / polar.drag_coefficient(best_cl), nonzero=True),
        limited_by_stall=optimum > aircraft.cl_max,
    )


@dataclass(frozen=True, slots=True)
class Climb:
    excess_w: float
    vertical_m_s: float
    angle_rad: float
    gradient: float
    required_w: float


def climb(point: FlightPoint, aircraft: Aircraft, polar: Polar, available_w: float) -> Climb:
    """Use propulsive power and level drag at the same airspeed for shallow paths only."""
    available = finite_scalar(available_w)
    if available < 0:
        raise AeronauticsError("Negative useful power", message_key="aero.badPower")
    required = level_flight(point, aircraft, polar).power_w
    excess = checked_result(available - required)
    vertical = checked_result(excess / aircraft.weight_n, nonzero=excess != 0)
    sine = checked_result(vertical / point.speed_m_s, nonzero=vertical != 0)
    limit = math.sin(MAX_PATH_RAD)
    if math.isclose(abs(sine), limit, rel_tol=1e-12):
        sine = math.copysign(limit, sine)
    elif abs(sine) > limit:
        raise AeronauticsError("Outside shallow path model", message_key="aero.steep")
    angle = math.asin(sine)
    return Climb(excess, vertical, angle, math.tan(angle), required)


@dataclass(frozen=True, slots=True)
class Turn:
    load_factor: float
    radius_m: float | None
    stall_m_s: float
    cl: float


def turn(point: FlightPoint, aircraft: Aircraft, bank_rad: float) -> Turn:
    """Coordinated level turn. The radius is unsigned, or absent in straight flight."""
    bank = abs(finite_scalar(bank_rad))
    if bank >= math.pi / 2:
        raise AeronauticsError("Invalid bank angle", message_key="aero.badBank")
    load = 1 / math.cos(bank)
    cl = aircraft.required_cl(point, load)
    radius = None
    if bank:
        v = point.speed_m_s
        radius = checked_result((v / GRAVITY_M_S2) * v / math.tan(bank), nonzero=True)
    return Turn(load, radius, aircraft.speed_for_lift(point, aircraft.cl_max, load), cl)


@dataclass(frozen=True, slots=True)
class Balance:
    margin: float
    cm_cg: float
    moment_nm: float
    correction_nm: float
    trim_cg: float
    cl: float


def balance(
    point: FlightPoint,
    aircraft: Aircraft,
    chord_m: float,
    cg: float,
    neutral: float,
    cm_focus: float,
) -> Balance:
    """Level flight, nose-up positive. Stations increase aft from the leading edge.

    The whole-aircraft neutral point is the reference for a constant pitching
    moment coefficient. Neglect vertical offsets and thrust moments.
    """
    chord = _positive(chord_m, "aero.badChord")
    cg, neutral, cm_focus = map(finite_scalar, (cg, neutral, cm_focus))
    if not (0 <= cg <= 1 and 0 <= neutral <= 1):
        raise AeronauticsError("Station outside reference chord", message_key="aero.badStation")
    cl = aircraft.required_cl(point)
    margin = neutral - cg
    cm = checked_result(cm_focus - margin * cl)
    scale = checked_result(point.dynamic_pressure_pa * aircraft.area_m2 * chord, nonzero=True)
    moment = checked_result(cm * scale, nonzero=cm != 0)
    trim = checked_result(neutral - cm_focus / cl)
    return Balance(margin, cm, moment, -moment, trim, cl)
