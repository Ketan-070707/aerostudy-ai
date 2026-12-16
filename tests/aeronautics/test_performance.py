"""SPEC §8.7 performance references, independent balances and domain checks."""

import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.aeronautics.flight import AeronauticsError, flight_point
from aerostudy.aeronautics.performance import Aircraft, Polar, balance, climb, level_flight, turn

PLANE = Aircraft(1200, 16.2, 1.5)
POLAR = Polar(0.025, 0.045)
POINT = flight_point(altitude_m=0, speed_m_s=65)
WEIGHT_N = 11767.98


def test_polar_from_geometry() -> None:
    assert Polar.from_geometry(0.025, 0.8, 8).k == pytest.approx(0.0497359197162)
    assert Polar.from_geometry(0.025, 1, 8).k == pytest.approx(1 / (8 * math.pi))
    assert POLAR.drag_coefficient(0) == 0.025
    assert POLAR.drag_coefficient(-0.5) == pytest.approx(0.03625)


def test_level_reference() -> None:
    # Independent root of L = mg, then minimize parasite + induced drag over speed.
    level = level_flight(POINT, PLANE, POLAR)
    assert level.cl == pytest.approx(0.280707677526888)
    assert level.cd == pytest.approx(0.0285458560100143)
    assert level.thrust_n == pytest.approx(1048.06360336126 + 148.651305074229)
    assert level.power_w == pytest.approx(77786.4690483065)
    assert level.ratio == pytest.approx(9.83357014862)
    assert level.stall_m_s == pytest.approx(28.11867632673)
    assert level.best_speed_m_s == pytest.approx(39.88950328842)
    assert level.best_ratio == pytest.approx(14.90711985)
    assert not level.limited_by_stall


def test_best_ratio_limited_by_stall() -> None:
    level = level_flight(POINT, Aircraft(1200, 16.2, 0.5), POLAR)
    assert level.limited_by_stall
    assert level.best_speed_m_s == pytest.approx(level.stall_m_s)
    assert level.best_ratio == pytest.approx(0.5 / 0.03625)


@pytest.mark.parametrize(
    ("watts", "vertical", "degrees", "gradient"),
    [
        (100000, 1.887624805, 1.664125263, 0.02905263488),
        (0, -6.610010303, -5.83663855, -0.102222399),
    ],
)
def test_excess_power(watts: float, vertical: float, degrees: float, gradient: float) -> None:
    path = climb(POINT, PLANE, POLAR, watts)
    assert path.excess_w == pytest.approx(watts - 77786.4690483065)
    assert path.vertical_m_s == pytest.approx(vertical)
    assert math.degrees(path.angle_rad) == pytest.approx(degrees)
    assert path.gradient == pytest.approx(gradient)


def test_climb_limits() -> None:
    required = level_flight(POINT, PLANE, POLAR).power_w
    assert climb(POINT, PLANE, POLAR, required).vertical_m_s == pytest.approx(0)
    for angle in (9.99, 10.01):
        watts = required + 65 * WEIGHT_N * math.sin(math.radians(angle))
        if angle < 10:
            assert math.degrees(climb(POINT, PLANE, POLAR, watts).angle_rad) == pytest.approx(angle)
        else:
            with pytest.raises(AeronauticsError):
                climb(POINT, PLANE, POLAR, watts)


@pytest.mark.parametrize(("speed", "degrees"), [(30, 10), (97, -10)])
def test_inclusive_climb_boundary(speed: float, degrees: float) -> None:
    point = flight_point(altitude_m=0, speed_m_s=speed)
    required = level_flight(point, PLANE, POLAR).power_w
    available = required + speed * WEIGHT_N * math.sin(math.radians(degrees))
    path = climb(point, PLANE, POLAR, available)
    assert math.degrees(path.angle_rad) == pytest.approx(degrees)


def test_coordinated_turn() -> None:
    straight = turn(POINT, PLANE, 0)
    assert straight.load_factor == 1 and straight.radius_m is None
    for angle in (-math.pi / 3, math.pi / 3):
        banked = turn(POINT, PLANE, angle)
        assert banked.load_factor == pytest.approx(2)
        assert banked.radius_m == pytest.approx(248.73987420028)
        assert banked.stall_m_s == pytest.approx(39.76581341724)
        assert banked.cl == pytest.approx(0.56141535505)
    slow = flight_point(altitude_m=0, speed_m_s=35)
    assert turn(slow, PLANE, 0).stall_m_s < 35
    with pytest.raises(AeronauticsError):
        turn(slow, PLANE, math.pi / 3)


def test_pitch_balance() -> None:
    result = balance(POINT, PLANE, 1.5, 0.25, 0.35, 0.02)
    assert result.margin == pytest.approx(0.1)
    assert result.cm_cg == pytest.approx(-0.00807076775269)
    assert result.moment_nm == pytest.approx(1257.67632403351 - 0.15 * WEIGHT_N)
    assert result.correction_nm == pytest.approx(507.52067596649)
    assert result.trim_cg == pytest.approx(0.27875150342803)
    trimmed = balance(POINT, PLANE, 1.5, result.trim_cg, 0.35, 0.02)
    assert trimmed.moment_nm == pytest.approx(0, abs=1e-9)
    assert balance(POINT, PLANE, 1.5, 0, 0, 0.02).trim_cg < 0
    assert balance(POINT, PLANE, 1.5, 1, 1, -0.02).trim_cg > 1


def test_neutral_margin_is_not_necessarily_trimmed() -> None:
    untrimmed = balance(POINT, PLANE, 1.5, 0.3, 0.3, 0.02)
    assert untrimmed.margin == 0
    assert untrimmed.cm_cg == 0.02
    assert untrimmed.moment_nm > 0
    trimmed = balance(POINT, PLANE, 1.5, 0.3, 0.3, 0)
    assert trimmed.moment_nm == 0 and trimmed.trim_cg == 0.3


def test_stall_boundary_and_numerical_range() -> None:
    stall = level_flight(POINT, PLANE, POLAR).stall_m_s
    limit = flight_point(altitude_m=0, speed_m_s=stall)
    assert level_flight(limit, PLANE, POLAR).cl == pytest.approx(PLANE.cl_max)
    with pytest.raises(AeronauticsError):
        POLAR.drag_coefficient(1e250)
    with pytest.raises(AeronauticsError):
        level_flight(POINT, Aircraft(1e308, 16.2, 1.5), POLAR)
    with pytest.raises(AeronauticsError):
        turn(POINT, PLANE, 1e-320)


@given(st.floats(0, 10000), st.floats(60, 120))
def test_weight_balance_and_best_ratio(altitude: float, speed: float) -> None:
    point = flight_point(altitude_m=altitude, speed_m_s=speed)
    level = level_flight(point, PLANE, POLAR)
    assert level.cl * point.dynamic_pressure_pa * 16.2 == pytest.approx(WEIGHT_N)
    assert level.ratio <= level.best_ratio + 1e-12
    best = flight_point(altitude_m=altitude, speed_m_s=level.best_speed_m_s)
    optimum = level_flight(best, PLANE, POLAR)
    assert optimum.cd == pytest.approx(0.05)
    assert optimum.ratio == pytest.approx(level.best_ratio)


@pytest.mark.parametrize("speed", [0, 28])
def test_no_flight_below_stall(speed: float) -> None:
    point = flight_point(altitude_m=0, speed_m_s=speed)
    with pytest.raises(AeronauticsError):
        level_flight(point, PLANE, POLAR)
    with pytest.raises(AeronauticsError):
        climb(point, PLANE, POLAR, 100000)
    with pytest.raises(AeronauticsError):
        turn(point, PLANE, 0)
    with pytest.raises(AeronauticsError):
        balance(point, PLANE, 1.5, 0.25, 0.35, 0.02)


@pytest.mark.parametrize("bad", [0, -1, math.nan, math.inf])
def test_positive_parameters(bad: float) -> None:
    with pytest.raises(AeronauticsError):
        Polar(bad, 0.045)
    with pytest.raises(AeronauticsError):
        Polar(0.025, bad)
    with pytest.raises(AeronauticsError):
        Polar.from_geometry(0.025, bad, 8)
    with pytest.raises(AeronauticsError):
        Polar.from_geometry(0.025, 0.8, bad)
    for args in ((bad, 16.2, 1.5), (1200, bad, 1.5), (1200, 16.2, bad)):
        with pytest.raises(AeronauticsError):
            Aircraft(*args)
    with pytest.raises(AeronauticsError):
        balance(POINT, PLANE, bad, 0.25, 0.35, 0.02)


def test_invalid_inputs() -> None:
    with pytest.raises(AeronauticsError):
        Polar.from_geometry(0.025, 1.01, 8)
    with pytest.raises(AeronauticsError):
        POLAR.drag_coefficient(math.nan)
    for watts in (-1, math.inf, 1e7):
        with pytest.raises(AeronauticsError):
            climb(POINT, PLANE, POLAR, watts)
    for bank in (-math.pi / 2, math.pi / 2, 2 * math.pi, math.nan):
        with pytest.raises(AeronauticsError):
            turn(POINT, PLANE, bank)
    for cg, neutral, cm in ((-0.01, 0.35, 0), (0.25, 1.01, 0), (0.25, 0.35, math.nan)):
        with pytest.raises(AeronauticsError):
            balance(POINT, PLANE, 1.5, cg, neutral, cm)
