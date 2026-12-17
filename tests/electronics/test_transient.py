from math import exp, pi, sqrt

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.electronics.dc import CircuitError
from aerostudy.electronics.transient import step


def test_rc_at_tau() -> None:
    response = step(12, 1000, capacitance=1e-6)
    assert response.scale_s == pytest.approx(0.001)
    k = response.seconds.index(response.scale_s)
    assert response.volts[0] == 0 and response.amps[0] == 0.012
    assert response.volts[k] == pytest.approx(12 * (1 - exp(-1)))
    assert response.numeric_volts[k] == pytest.approx(7.5854467)
    assert response.numeric_amps[k] == pytest.approx(0.012 / exp(1))


def test_rl_at_tau() -> None:
    response = step(5, 10, inductance=0.01)
    k = response.seconds.index(response.scale_s)
    assert response.amps[0] == 0 and response.volts[0] == 5
    assert response.amps[k] == pytest.approx(0.5 * (1 - exp(-1)))
    assert response.numeric_volts[k] == pytest.approx(5 * exp(-1))


@pytest.mark.parametrize("r", [0.1, 100, 199.999999, 200, 200.000001, 400, 20000])
def test_series(r: float) -> None:
    response = step(12, r, inductance=0.01, capacitance=1e-6)
    assert response.volts[0] == response.amps[0] == 0
    assert response.scale_s == pytest.approx(1e-4)
    assert response.damping == pytest.approx(r / 200)
    assert response.numeric_volts == pytest.approx(response.volts, abs=1e-7)
    assert response.numeric_amps == pytest.approx(response.amps, abs=1e-9)
    assert response.seconds == sorted(set(response.seconds))
    if r == 200:
        k = response.seconds.index(response.scale_s)
        assert response.volts[k] == pytest.approx(12 * (1 - 2 / exp(1)))
        assert response.amps[k] == pytest.approx(0.12 / exp(1))
    if r == 100:
        assert max(response.volts) == pytest.approx(12 * (1 + exp(-pi / sqrt(3))), rel=0.001)
    if r >= 200:
        assert max(response.volts) <= 12


@pytest.mark.parametrize("invalid", [0, -1, float("nan"), float("inf")])
def test_bounds(invalid: float) -> None:
    with pytest.raises(CircuitError):
        step(1, invalid, capacitance=0.1)
    with pytest.raises(CircuitError):
        step(1, 10, inductance=invalid)
    with pytest.raises(CircuitError):
        step(1, 10, capacitance=invalid)
    with pytest.raises(CircuitError):
        step(1, 10)


@settings(max_examples=12, deadline=None)
@given(st.integers(-100, 100), st.integers(1, 100000))
def test_rc_kirchhoff(e: int, r: int) -> None:
    response = step(e, r, capacitance=1e-6)
    for v, i in zip(response.numeric_volts, response.numeric_amps, strict=True):
        assert v + r * i == pytest.approx(e)
