"""Dry ISA and steady aerodynamic forces for educational use (SPEC §8.7).

All inputs and outputs are SI. Altitude is geopotential, speed is true airspeed.
Lift and drag coefficients are supplied for the same reference area and flow
conditions. No level-flight constraint, polar or compressibility correction.
"""

import math
import sys
from dataclasses import dataclass

from aerostudy.core.errors import AeroStudyError

GRAVITY_M_S2 = 9.80665
GAS_CONSTANT_J_KG_K = 287.053
GAMMA = 1.4
SEA_LEVEL_K = 288.15
SEA_LEVEL_PA = 101325.0
LAPSE_K_M = 0.0065
TROPOPAUSE_M = 11000.0
MAX_ALTITUDE_M = 20000.0


class AeronauticsError(AeroStudyError):
    default_message_key = "aero.invalid"


@dataclass(frozen=True, slots=True)
class Atmosphere:
    altitude_m: float
    temperature_k: float
    pressure_pa: float
    density_kg_m3: float
    speed_of_sound_m_s: float
    dynamic_viscosity_pa_s: float


@dataclass(frozen=True, slots=True)
class Forces:
    lift_n: float
    drag_n: float
    lift_to_drag: float | None


@dataclass(frozen=True, slots=True)
class FlightPoint:
    air: Atmosphere
    speed_m_s: float
    dynamic_pressure_pa: float
    mach: float

    def reynolds(self, chord_m: float) -> float:
        chord = finite_scalar(chord_m)
        if chord <= 0:
            raise AeronauticsError("Non-positive chord", message_key="aero.badChord")
        inverse_nu = self.air.density_kg_m3 / self.air.dynamic_viscosity_pa_s
        return checked_result(inverse_nu * self.speed_m_s * chord, nonzero=self.speed_m_s > 0)

    def forces(self, *, area_m2: float, cl: float, cd: float) -> Forces:
        """Return signed lift and non-negative drag. L/D is undefined when drag is zero."""
        area, cl, cd = map(finite_scalar, (area_m2, cl, cd))
        if area <= 0:
            raise AeronauticsError("Non-positive wing area", message_key="aero.badArea")
        if cd < 0:
            raise AeronauticsError("Negative drag coefficient", message_key="aero.badDrag")
        scale = checked_result(self.dynamic_pressure_pa * area, nonzero=self.speed_m_s > 0)
        lift = checked_result(scale * cl, nonzero=scale > 0 and cl != 0)
        drag = checked_result(scale * cd, nonzero=scale > 0 and cd > 0)
        ratio = checked_result(cl / cd, nonzero=cl != 0) if drag else None
        return Forces(lift, drag, ratio)


def finite_scalar(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise AeronauticsError("Expected a real SI scalar")
    try:
        number = float(value)
    except OverflowError as exc:
        raise AeronauticsError("Scalar outside floating-point range") from exc
    if not math.isfinite(number):
        raise AeronauticsError("Non-finite scalar")
    return number


def checked_result(value: float, *, nonzero: bool = False) -> float:
    """Reject results that lost precision at the limits of the floating-point range."""
    if nonzero and value == 0:
        raise AeronauticsError("Result underflow")
    if not math.isfinite(value) or 0 < abs(value) < sys.float_info.min:
        raise AeronauticsError("Non-finite or subnormal result")
    return value


def sutherland(temperature_k: float) -> float:
    """Dynamic viscosity of air in Pa·s (U.S. Standard Atmosphere 1976, §1.3.11)."""
    temperature_k = finite_scalar(temperature_k)
    if temperature_k <= 0:
        raise AeronauticsError("Non-positive absolute temperature", message_key="aero.badTemp")
    viscosity = 1.458e-6 * math.sqrt(temperature_k) / (1 + 110.4 / temperature_k)
    return checked_result(viscosity, nonzero=True)


def isa(altitude_m: float) -> Atmosphere:
    """Integrate hydrostatic equilibrium in the two ISA layers, 0 to 20 km inclusive."""
    h = finite_scalar(altitude_m)
    if not 0 <= h <= MAX_ALTITUDE_M:
        raise AeronauticsError("Altitude outside ISA domain", message_key="aero.badAltitude")
    # Above the tropopause start from the unrounded boundary pressure.
    temperature = SEA_LEVEL_K - LAPSE_K_M * min(h, TROPOPAUSE_M)
    exponent = GRAVITY_M_S2 / (GAS_CONSTANT_J_KG_K * LAPSE_K_M)
    pressure = SEA_LEVEL_PA * (temperature / SEA_LEVEL_K) ** exponent
    rt = GAS_CONSTANT_J_KG_K * temperature
    if h > TROPOPAUSE_M:
        pressure *= math.exp(-GRAVITY_M_S2 * (h - TROPOPAUSE_M) / rt)
    return Atmosphere(
        h, temperature, pressure, pressure / rt, math.sqrt(GAMMA * rt), sutherland(temperature)
    )


def flight_point(*, altitude_m: float, speed_m_s: float) -> FlightPoint:
    """Calculate the free stream before applying any aircraft-specific inputs."""
    air = isa(altitude_m)
    speed = finite_scalar(speed_m_s)
    if speed < 0:
        raise AeronauticsError("Negative airspeed", message_key="aero.badSpeed")
    q = checked_result(0.5 * air.density_kg_m3 * speed * speed, nonzero=speed > 0)
    mach = checked_result(speed / air.speed_of_sound_m_s, nonzero=speed > 0)
    return FlightPoint(air, speed, q, mach)
