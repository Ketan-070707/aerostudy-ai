from math import nan, pi

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mechanics.strength import StrengthError, circle, flanged, rectangle


def test_axial() -> None:
    bar = circle(0.01)
    stress, delta = bar.axial(10000, 2, 200e9)
    assert stress / 1e6 == pytest.approx(127.323954)
    assert delta * 1000 == pytest.approx(1.27323954)
    assert bar.axial(-10000, 2, 200e9) == (-stress, -delta)
    assert bar.axial(0, 1, 1e9) == (0, 0)


def test_rectangle() -> None:
    s = rectangle(0.05, 0.1)
    assert s.ix * 1e12 == pytest.approx(4166666.66667)
    assert s.iy == pytest.approx(s.ix / 4)
    assert s.bending(10000, 0.05) == pytest.approx(120e6)
    assert s.bending(10000, -0.05) == pytest.approx(-120e6)
    assert s.shear(5000) == pytest.approx(1e6)
    with pytest.raises(StrengthError):
        s.torsion(1, 1, 1, 0)


def test_tube() -> None:
    shaft = circle(0.04, 0.02)
    assert shaft.area == pytest.approx(pi * 0.0003)
    assert shaft.ix == pytest.approx(pi * (0.04**4 - 0.02**4) / 64)
    tau, angle = shaft.torsion(100, 2, 80e9, 0.02)
    assert tau == pytest.approx(8488263.63)
    assert angle == pytest.approx(0.01061032954)
    with pytest.raises(StrengthError):
        shaft.torsion(1, 2, 80e9, 0.005)


def test_profiles() -> None:
    i = flanged(0.1, 0.2, 0.01, 0.02, dual=True)
    assert i.ix == pytest.approx((0.1 * 0.2**3 - 0.09 * 0.16**3) / 12)
    assert i.iy == pytest.approx((0.04 * 0.1**3 + 0.16 * 0.01**3) / 12)
    tee = flanged(0.1, 0.2, 0.01, 0.02, dual=False)
    assert tee.center == pytest.approx((0.0018 * 0.09 + 0.002 * 0.19) / 0.0038)
    assert tee.area == pytest.approx(0.0038)
    with pytest.raises(StrengthError):
        tee.bending(1, 0.09)
    assert tee.bending(1, -0.09) < 0


@pytest.mark.parametrize("bad", [0, -1, nan, float("inf")])
def test_invalid(bad: float) -> None:
    with pytest.raises(StrengthError):
        circle(bad)
    with pytest.raises(StrengthError):
        rectangle(0.1, bad)
    with pytest.raises(StrengthError):
        circle(0.01).axial(1, 1, bad)
    with pytest.raises(StrengthError):
        circle(0.01).torsion(1, bad, 1, 0)


def test_invalid_geometry() -> None:
    with pytest.raises(StrengthError):
        circle(0.01, 0.01)
    with pytest.raises(StrengthError):
        flanged(0.05, 0.1, 0.015, 0.05, dual=True)
    with pytest.raises(StrengthError):
        flanged(0.05, 0.1, 0.055, 0.01, dual=False)


@given(st.integers(1, 100), st.integers(2, 30))
def test_fourth_power(size: int, k: int) -> None:
    assert circle(k * size).ix == pytest.approx(circle(size).ix * k**4)
