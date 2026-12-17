import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.electronics.dc import Branch, CircuitError
from aerostudy.electronics.diodes import bias


def circuit(e: float, device: str = "D1", value: float = 0.7) -> list[Branch]:
    return [
        Branch("V1", "in", "0", e),
        Branch("R1", "in", "out", 1000),
        Branch(device, "out", "0", value),
    ]


@settings(max_examples=30, deadline=None)
@given(st.integers(-20, 20))
def test_forward(e: int) -> None:
    dc = bias(circuit(e))
    assert dc.volts["out"] == pytest.approx(min(e, 0.7))
    assert dc.amps["D1"] == pytest.approx(max(e - 0.7, 0) / 1000)
    assert dc.states["D1"] == ("forward" if e > 0.7 else "off")
    assert sum(dc.watts.values()) == pytest.approx(0, abs=1e-12)


@pytest.mark.parametrize(
    ("e", "out", "state"),
    [(-12, -5.1, "reverse"), (-4, -4, "off"), (3, 0.7, "forward"), (-5.1, -5.1, "off")],
)
def test_zener(e: float, out: float, state: str) -> None:
    dc = bias(circuit(e, "Z1", 5.1))
    assert dc.volts["out"] == pytest.approx(out)
    assert dc.states["Z1"] == state
    assert dc.amps["Z1"] == pytest.approx((e - out) / 1000)
    assert dc.watts["Z1"] >= 0


def test_series_pair_and_current_source() -> None:
    parts = [*circuit(5)[:2], Branch("D1", "out", "mid", 0.6), Branch("D2", "mid", "0", 0.7)]
    assert bias(parts).volts["out"] == pytest.approx(1.3)
    current = bias([Branch("I1", "0", "x", 0.002), Branch("D1", "x", "0", 0.7)])
    assert current.amps["D1"] == 0.002


def test_multiple_or_impossible_states() -> None:
    with pytest.raises(CircuitError):
        bias([*circuit(5), Branch("D2", "out", "0", 0.7)])
    with pytest.raises(CircuitError):
        bias([Branch("V1", "x", "0", 2), Branch("D1", "x", "0", 0.7)])
    with pytest.raises(CircuitError):
        bias(circuit(5, "D1", 0))
    with pytest.raises(CircuitError):
        bias([*circuit(5), Branch("D1", "out", "0", 0.6)])
