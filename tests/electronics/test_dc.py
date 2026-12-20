import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.electronics.dc import Branch, CircuitError, solve

DIVIDER = [
    Branch("V1", "in", "0", 12),
    Branch("R1", "in", "out", 1000),
    Branch("R2", "out", "0", 2000),
]


def test_divider_and_equivalent() -> None:
    dc = solve(DIVIDER, ("out", "0"))
    assert dc.volts == {"0": 0, "in": 12, "out": 8}
    assert dc.amps == {"V1": -0.004, "R1": 0.004, "R2": 0.004}
    assert dc.watts == {"V1": -0.048, "R1": 0.016, "R2": 0.032}
    assert dc.port
    assert dc.port.voltage == 8
    assert dc.port.resistance == pytest.approx(2000 / 3)
    assert dc.port.norton == 0.012
    reverse = solve(DIVIDER, ("0", "out")).port
    assert reverse and reverse.norton == -0.012


def test_source_and_ideal_port() -> None:
    dc = solve([Branch("I1", "0", "a", 0.002), Branch("R1", "a", "0", 1500)], ("a", "0"))
    assert dc.volts["a"] == 3
    assert dc.port and dc.port.resistance == 1500 and dc.port.norton == 0.002
    ideal = solve(DIVIDER, ("in", "0")).port
    assert ideal and ideal.resistance == 0 and ideal.norton is None


def test_dc_limits_and_wire() -> None:
    dc = solve(
        [
            Branch("V1", "a", "0", 5),
            Branch("L1", "a", "b", 0.01),
            Branch("W1", "b", "c", 0),
            Branch("C1", "c", "0", 1e-6),
            Branch("R1", "c", "0", 500),
        ]
    )
    assert dc.volts["c"] == 5
    assert dc.amps["C1"] == 0 and dc.amps["L1"] == dc.amps["W1"] == 0.01


@pytest.mark.parametrize(
    ("key", "circuit"),
    [
        ("ground", [Branch("R1", "in", "out", 10)]),
        ("floating", [*DIVIDER, Branch("R3", "c", "d", 10)]),
        ("floating", [Branch("I1", "0", "a", 1)]),
        ("short", [*DIVIDER, Branch("W1", "in", "0", 0)]),
        ("loop", [*DIVIDER, Branch("V2", "out", "0", 8), Branch("V3", "in", "out", 4)]),
        ("invalid", [*DIVIDER, Branch("R3", "out", "0", 0)]),
        ("invalid", [*DIVIDER, Branch("R3", "out", "0", float("nan"))]),
        ("invalid", [*DIVIDER, DIVIDER[0]]),
    ],
)
def test_invalid(key: str, circuit: list[Branch]) -> None:
    with pytest.raises(CircuitError) as err:
        solve(circuit)
    assert err.value.message_key == "dc." + key


@given(st.integers(1, 100000), st.integers(1, 100000), st.integers(-100, 100))
def test_laws(a: int, b: int, e: int) -> None:
    dc = solve([Branch("V1", "x", "0", e), Branch("R1", "x", "y", a), Branch("R2", "y", "0", b)])
    assert dc.volts["y"] == pytest.approx(e * b / (a + b))
    assert dc.amps["V1"] == -dc.amps["R1"] == -dc.amps["R2"]
    assert sum(dc.watts.values()) == pytest.approx(0, abs=1e-9)
