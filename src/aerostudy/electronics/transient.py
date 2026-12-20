"""Series response to an ideal voltage step at t=0, initially at rest.

SI inputs. The measured voltage is across C in RC and RLC, across L in RL.
The two solvers use dimensionless time to preserve accuracy across SI prefixes.
"""

from dataclasses import dataclass
from importlib import import_module
from math import cos, exp, expm1, isfinite, pi, sin, sqrt
from typing import Any

from aerostudy.electronics.dc import CircuitError


@dataclass(frozen=True)
class Response:
    scale_s: float
    damping: float | None
    seconds: list[float]
    volts: list[float]
    amps: list[float]
    numeric_volts: list[float]
    numeric_amps: list[float]


def _second_order(x: float, z: float) -> tuple[float, float]:
    """Normalized capacitor voltage and derivative. Avoid subtracting close roots."""
    if z < 1:
        w = sqrt((1 - z) * (1 + z))
        envelope = exp(-z * x)
        slope = envelope * sin(w * x) / w
        return 1 - envelope * cos(w * x) - z * slope, slope
    if z == 1:
        return -expm1(-x) - x * exp(-x), x * exp(-x)
    gap = 2 * sqrt((z - 1) * (z + 1))
    slow = 1 / (z + gap / 2)
    slope = exp(-slow * x) * (-expm1(-gap * x)) / gap
    return -expm1(-slow * x) - slow * slope, slope


def _integrate(times: list[float], z: float | None) -> list[tuple[float, float]]:
    """Integrate dy/dx = 1-y or y'' + 2ζy' + y = 1 independently."""
    integrate: Any = import_module("scipy.integrate")

    def derivative(_x: float, y: list[float]) -> list[float]:
        if z is None:
            return [1 - y[0]]
        return [y[1], 1 - y[0] - 2 * z * y[1]]

    solution = integrate.solve_ivp(
        derivative,
        (0, times[-1]),
        [0.0] if z is None else [0.0, 0.0],
        t_eval=times,
        method="Radau" if z is not None and z > 3 else "DOP853",
        rtol=1e-10,
        atol=1e-12,
    )
    if not solution.success:
        raise CircuitError("Integration failed", message_key="step.integration")
    return [(float(row[0]), float(row[1] if z is not None else 1 - row[0])) for row in solution.y.T]


def step(
    voltage: float,
    resistance: float,
    *,
    inductance: float | None = None,
    capacitance: float | None = None,
) -> Response:
    """Voltage (V), resistance (Ω), inductance (H), capacitance (F)."""
    if (
        (inductance is None and capacitance is None)
        or not abs(voltage) <= 1e12
        or any(
            not 1e-12 <= v <= 1e12 for v in (resistance, inductance, capacitance) if v is not None
        )
    ):
        raise CircuitError("Invalid step parameters", message_key="step.invalid")
    z = None
    end = 8.0
    current = voltage / resistance
    if capacitance is not None and inductance is not None:
        scale = sqrt(inductance * capacitance)
        impedance = sqrt(inductance / capacitance)
        current = voltage / impedance
        z = resistance / (2 * impedance)
        if z > 1000:
            raise CircuitError("Excessive stiffness", message_key="step.stiff")
        end = min(8 / z, 16 * pi) if z < 1 else 8 * (z + sqrt(z * z - 1))
    elif capacitance is not None:
        scale = resistance * capacitance
    else:
        assert inductance is not None
        scale = inductance / resistance
    points = {end * i / 640 for i in range(641)} | {1.0}
    if z is not None and z > 1:
        points.update(4 * i / (z * 100) for i in range(101))
    times = sorted(points)
    exact = [_second_order(x, z) if z is not None else (-expm1(-x), exp(-x)) for x in times]
    numerical = _integrate(times, z)
    if any(
        not isfinite(y) or abs(y - a) > 1e-7
        for ref, num in zip(exact, numerical, strict=True)
        for a, y in zip(ref, num, strict=True)
    ):
        raise CircuitError("Inconsistent step solutions", message_key="step.integration")

    def physical(states: list[tuple[float, float]]) -> tuple[list[float], list[float]]:
        if capacitance is None:
            return [voltage * dy for _, dy in states], [current * y for y, _ in states]
        return [voltage * y for y, _ in states], [current * dy for _, dy in states]

    return Response(scale, z, [scale * x for x in times], *physical(exact), *physical(numerical))
