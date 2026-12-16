import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mathematics.units import UnitError, convert, parse_si


@pytest.mark.parametrize(
    ("text", "unit", "value"),
    [
        ("65 km/h", "m/s", 65 / 3.6),
        ("-40 °C", "K", 233.15),
        ("1,2e3 mm", "m", 1.2),
        ("0 N", "N", 0),
        ("1 kN", "N", 1000),
        ("1 MPa", "Pa", 1e6),
        ("1 mm²", "m²", 1e-6),
        ("1 kΩ", "Ω", 1000),
        ("1 nF", "F", 1e-9),
        ("1 kt", "m/s", 1852 / 3600),
    ],
)
def test_si(text: str, unit: str, value: float) -> None:
    assert parse_si(text, unit) == pytest.approx(value)


@pytest.mark.parametrize(
    "text", ["", "1", "nan m", "1e999 m", "5 s", "5 rm", "1+2 m", "1 m/s", "1 m**9999"]
)
def test_invalid(text: str) -> None:
    with pytest.raises(UnitError):
        parse_si(text, "m")


@given(st.floats(-1e8, 1e8))
def test_round_trip(speed: float) -> None:
    assert convert(convert(speed, "km/h", "m/s"), "m/s", "km/h") == pytest.approx(speed)


def test_invalid_target_or_nonfinite() -> None:
    with pytest.raises(UnitError):
        convert(float("inf"), "m", "km")
    with pytest.raises(UnitError):
        parse_si("1 km", "km")


def test_every_supported_symbol_round_trips() -> None:
    from aerostudy.mathematics.units import GROUPS

    for group in GROUPS:
        for unit in group:
            assert convert(parse_si(f"1 {unit}", group[0]), group[0], unit) == pytest.approx(1)
