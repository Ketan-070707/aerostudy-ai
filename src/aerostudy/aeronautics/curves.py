"""Educational drag polar and steady flight samples, without extrapolating below stall."""

from dataclasses import dataclass

from aerostudy.aeronautics.flight import FlightPoint, checked_result, flight_point
from aerostudy.aeronautics.performance import Aircraft, Polar, level_flight


@dataclass(frozen=True)
class Curve:
    name: str
    x: tuple[float, ...]
    y: tuple[float, ...]
    selected: float


def polar_curve(polar: Polar, cl: float) -> Curve:
    """Include the selected CL and zero lift. This algebraic model has no stall."""
    limit = checked_result(max(1.5, 1.1 * abs(cl)))
    x = tuple(sorted({limit * (i / 100) for i in range(-100, 101)} | {cl}))
    return Curve("polar", x, tuple(polar.drag_coefficient(c) for c in x), cl)


def level_curves(point: FlightPoint, plane: Aircraft, polar: Polar) -> tuple[Curve, Curve]:
    """True speed (m/s), useful power (kW) and thrust (N) at fixed ISA altitude."""
    level = level_flight(point, plane, polar)
    start = level.stall_m_s
    stop = checked_result(max(start * 2, level.best_speed_m_s * 1.25, point.speed_m_s * 1.25))
    speeds = tuple(
        sorted(
            {start + (stop - start) * (i / 200) for i in range(201)}
            | {point.speed_m_s, level.best_speed_m_s}
        )
    )
    power: list[float] = []
    thrust: list[float] = []
    for speed in speeds:
        sample = flight_point(altitude_m=point.air.altitude_m, speed_m_s=speed)
        result = level_flight(sample, plane, polar)
        power.append(result.power_w / 1000)
        thrust.append(result.thrust_n)
    return (
        Curve("power", speeds, tuple(power), point.speed_m_s),
        Curve("thrust", speeds, tuple(thrust), point.speed_m_s),
    )
