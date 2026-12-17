import pytest

from aerostudy.aeronautics.curves import level_curves, polar_curve
from aerostudy.aeronautics.flight import flight_point
from aerostudy.aeronautics.performance import Aircraft, Polar


@pytest.mark.parametrize("h", [0, 5000, 11000, 20000])
def test_curves(h: float) -> None:
    point = flight_point(altitude_m=h, speed_m_s=150)
    plane = Aircraft(1200, 16.2, 1.5)
    polar = Polar(0.025, 0.045)
    power, thrust = level_curves(point, plane, polar)
    assert power.x == thrust.x and 150 in power.x
    assert power.x[0] == pytest.approx(
        (2 * 11767.98 / (point.air.density_kg_m3 * 16.2 * 1.5)) ** 0.5
    )
    assert list(power.x) == sorted(set(power.x))
    for speed, kw, n in zip(power.x, power.y, thrust.y, strict=True):
        scale = 0.5 * point.air.density_kg_m3 * 16.2 * speed**2
        assert n == pytest.approx(scale * 0.025 + 0.045 * 11767.98**2 / scale)
        assert kw == pytest.approx(n * speed / 1000)


def test_polar_curve() -> None:
    curve = polar_curve(Polar(0.025, 0.045), -2.5)
    assert -2.5 in curve.x and 0 in curve.x
    for cl, cd in zip(curve.x, curve.y, strict=True):
        assert cd == pytest.approx(0.025 + 0.045 * cl * cl)
