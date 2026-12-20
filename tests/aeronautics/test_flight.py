"""SPEC §8.7 references and physical invariants for the ISA and flight point."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.aeronautics.flight import AeronauticsError, flight_point, isa, sutherland
from aerostudy.mathematics.units import parse_si

EXAMPLE = dict(altitude_m=0.0, speed_m_s=65.0, area_m2=16.2, chord_m=1.5, cl=0.28, cd=0.035)


@pytest.mark.parametrize(
    ("height", "temperature", "pressure", "density", "sound", "viscosity"),
    [
        (0, 288.15, 101325, 1.2250, 340.29, 1.78938e-5),
        (5000, 255.65, 54020, 0.7361, 320.53, 1.62812e-5),
        (11000, 216.65, 22632, 0.3639, 295.07, 1.42161e-5),
        (20000, 216.65, 5475, 0.0880, 295.07, 1.42161e-5),
    ],
)
def test_isa_reference(
    height: float,
    temperature: float,
    pressure: float,
    density: float,
    sound: float,
    viscosity: float,
) -> None:
    air = isa(height)
    assert air.temperature_k == pytest.approx(temperature, abs=1e-10)
    assert air.pressure_pa == pytest.approx(pressure, abs=0.5)
    assert air.density_kg_m3 == pytest.approx(density, abs=0.00005)
    assert air.speed_of_sound_m_s == pytest.approx(sound, abs=0.005)
    assert air.dynamic_viscosity_pa_s == pytest.approx(viscosity, abs=5e-11)


def test_reference_point() -> None:
    point = flight_point(altitude_m=0, speed_m_s=65)
    forces = point.forces(area_m2=16.2, cl=0.28, cd=0.035)
    assert point.dynamic_pressure_pa == pytest.approx(2587.8, abs=0.05)
    assert forces.lift_n / 1000 == pytest.approx(11.74, abs=0.005)
    assert forces.drag_n / 1000 == pytest.approx(1.47, abs=0.005)
    assert forces.lift_to_drag == pytest.approx(8)
    assert point.mach == pytest.approx(0.191, abs=0.0005)
    assert point.reynolds(1.5) == pytest.approx(6.67e6, abs=5000)
    # Rounded C_L in the example does not produce exact level flight.
    assert forces.lift_n - 1200 * 9.80665 == pytest.approx(-29.67, abs=0.005)


def test_converted_units() -> None:
    point = flight_point(
        altitude_m=parse_si("5 km", "m"),
        speed_m_s=parse_si("234 km/h", "m/s"),
    )
    forces = point.forces(
        area_m2=parse_si("162000 cm²", "m²"),
        cl=0.28,
        cd=0.035,
    )
    assert point.air.altitude_m == 5000.0
    assert forces.lift_n == pytest.approx(7053.678825)
    assert forces.drag_n == pytest.approx(881.709853)
    assert point.mach == pytest.approx(0.202789467701)
    assert point.reynolds(parse_si("150 cm", "m")) == pytest.approx(4408234.86237)


def test_tropopause_is_continuous() -> None:
    middle = isa(11000)
    for height in (10999.999999, 11000.000001):
        air = isa(height)
        assert air.pressure_pa == pytest.approx(middle.pressure_pa, rel=2e-10)
        assert air.temperature_k == pytest.approx(middle.temperature_k, abs=1e-8)
    assert isa(20000).temperature_k == middle.temperature_k


def test_limits_of_lift_to_drag() -> None:
    still = flight_point(altitude_m=0, speed_m_s=0)
    forces = still.forces(area_m2=16.2, cl=0.28, cd=0.035)
    assert still.dynamic_pressure_pa == forces.lift_n == forces.drag_n == 0
    assert still.mach == still.reynolds(1.5) == 0
    assert forces.lift_to_drag is None
    point = flight_point(altitude_m=0, speed_m_s=65)
    ideal = point.forces(area_m2=16.2, cl=0.28, cd=0)
    assert ideal.lift_n > 0 and ideal.drag_n == 0 and ideal.lift_to_drag is None
    inverted = point.forces(area_m2=16.2, cl=-0.28, cd=0.035)
    assert inverted.lift_n < 0 and inverted.lift_to_drag == pytest.approx(-8)
    assert point.forces(area_m2=16.2, cl=0, cd=0.035).lift_to_drag == 0


def _evaluate(inputs: dict[str, float]) -> None:
    point = flight_point(altitude_m=inputs["altitude_m"], speed_m_s=inputs["speed_m_s"])
    point.reynolds(inputs["chord_m"])
    point.forces(area_m2=inputs["area_m2"], cl=inputs["cl"], cd=inputs["cd"])


@pytest.mark.parametrize("key", list(EXAMPLE))
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, True, "65", None])
def test_invalid_scalars(key: str, value: float) -> None:
    with pytest.raises(AeronauticsError):
        _evaluate({**EXAMPLE, key: value})


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("altitude_m", -0.001),
        ("altitude_m", 20000.001),
        ("speed_m_s", -1),
        ("area_m2", -1),
        ("area_m2", 0),
        ("chord_m", -1),
        ("chord_m", 0),
        ("cd", -1),
        ("speed_m_s", 1e200),
        ("speed_m_s", 1e-200),
        ("speed_m_s", 3e-162),
        ("cd", 1e-320),
    ],
)
def test_outside_domain(key: str, value: float) -> None:
    with pytest.raises(AeronauticsError):
        _evaluate({**EXAMPLE, key: value})


@pytest.mark.parametrize("temperature", [-1, 0, math.nan, math.inf])
def test_invalid_temperature(temperature: float) -> None:
    with pytest.raises(AeronauticsError):
        sutherland(temperature)


@given(st.floats(0, 19999))
def test_hydrostatic_profile(height: float) -> None:
    air, higher = isa(height), isa(height + 1)
    assert 0 < higher.density_kg_m3 < air.density_kg_m3
    assert 0 < higher.dynamic_viscosity_pa_s <= air.dynamic_viscosity_pa_s
    mean_density = (higher.density_kg_m3 + air.density_kg_m3) / 2
    assert air.pressure_pa - higher.pressure_pa == pytest.approx(9.80665 * mean_density, rel=1e-5)


@given(st.floats(0, 20000), st.floats(0.01, 300))
def test_scaling_with_speed(height: float, speed: float) -> None:
    point = flight_point(altitude_m=height, speed_m_s=speed)
    fast = flight_point(altitude_m=height, speed_m_s=2 * speed)
    forces = point.forces(area_m2=16.2, cl=0.28, cd=0.035)
    doubled = fast.forces(area_m2=16.2, cl=0.28, cd=0.035)
    assert doubled.lift_n == pytest.approx(4 * forces.lift_n)
    assert doubled.drag_n == pytest.approx(4 * forces.drag_n)
    assert fast.mach == pytest.approx(2 * point.mach)
    assert fast.reynolds(1.5) == pytest.approx(2 * point.reynolds(1.5))
    assert point.dynamic_pressure_pa == pytest.approx(0.7 * point.air.pressure_pa * point.mach**2)
