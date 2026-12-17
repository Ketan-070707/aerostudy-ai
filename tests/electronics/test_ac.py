from math import pi, sqrt

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.electronics.ac import analyze, resonance
from aerostudy.electronics.dc import Branch, CircuitError

RC = [Branch("V1", "in", "0", 1), Branch("R1", "in", "out", 1000), Branch("C1", "out", "0", 1e-6)]
FC = 1 / (2 * pi * 1e-3)


def test_cutoff() -> None:
    result = analyze(RC, FC, ("out", "0"))
    assert result.volts["out"] == pytest.approx(0.5 - 0.5j)
    assert result.amps["C1"] == pytest.approx(0.0005 + 0.0005j)
    assert result.amps["R1"] == pytest.approx(-result.amps["V1"])
    assert result.bode
    i = result.bode.hz.index(FC)
    assert result.bode.gain[i] == pytest.approx(-3.0103)
    assert result.bode.phase[i] == pytest.approx(-45)
    assert result.bode.hz[0] == pytest.approx(FC / 100)
    assert result.bode.hz[-1] == pytest.approx(FC * 100)


def test_inductor_and_capacitor() -> None:
    assert resonance(0.01, 1e-7) == pytest.approx(5032.92121)
    result = analyze(
        [Branch("I1", "0", "x", 1), Branch("L1", "x", "0", 0.01)], 100, phases={"I1": 90}
    )
    assert result.volts["x"] == pytest.approx(-2 * pi)
    assert analyze([Branch("V1", "in", "0", 1), Branch("L1", "in", "0", 0.01)], 100).amps[
        "L1"
    ] == pytest.approx(-1j / (2 * pi))


@pytest.mark.parametrize("f", [0, -1, float("inf"), float("nan")])
def test_bad_frequency(f: float) -> None:
    with pytest.raises(CircuitError):
        analyze(RC, f)


def test_invalid() -> None:
    with pytest.raises(CircuitError):
        analyze(RC, 100, ("out", "out"))
    with pytest.raises(CircuitError):
        analyze([*RC, Branch("I1", "0", "out", 0.1)], 100, ("out", "0"))
    with pytest.raises(CircuitError):
        resonance(0, 1)


@settings(max_examples=30, deadline=None)
@given(st.integers(1, 100000))
def test_transfer(hz: int) -> None:
    result = analyze(RC, hz)
    assert abs(result.volts["out"]) == pytest.approx(1 / sqrt(1 + (hz / FC) ** 2))


def test_parallel_resonance_rejected() -> None:
    parts = [Branch("I1", "0", "x", 1), Branch("L1", "x", "0", 0.01), Branch("C1", "x", "0", 1e-7)]
    with pytest.raises(CircuitError) as err:
        analyze(parts, resonance(0.01, 1e-7))
    assert err.value.message_key == "ac.singular"
