import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mechanics.beam import BeamError, Load, Support, Uniform, solve

SIMPLE = [Support(0, "pin"), Support(4, "roller")]


def test_center_load() -> None:
    beam = solve(4, SIMPLE, [Load(2, fy=-10000)])
    assert [r.fy for r in beam.reactions] == [5000, 5000]
    assert beam.peak("m") == (10000, 2)
    assert [s.t for s in beam.samples if s.x == 2] == [5000, -5000]
    assert beam.peak("n")[0] == 0


def test_distributed_and_unsampled_extremum() -> None:
    beam = solve(4, SIMPLE, [], [Uniform(0, 4, -5000)])
    assert [r.fy for r in beam.reactions] == [10000, 10000]
    assert beam.peak("m") == (10000, 2)
    partial = solve(4, SIMPLE, [], [Uniform(1, 3, -1200), Uniform(0, 4, -100)])
    assert partial.peak("m") == (2000, 2)
    shifted = solve(4, SIMPLE, [Load(1, fy=-1000)], [Uniform(0, 4, -3000)])
    assert shifted.peak("m")[1] == pytest.approx(5750 / 3000)


def test_console_and_axial_force() -> None:
    beam = solve(2, [Support(0, "fixed")], [Load(2, fx=800, fy=-1000)])
    assert beam.reactions == (Load(0, -800, 1000, 2000),)
    assert beam.peak("m") == (-2000, 0)
    assert beam.peak("n")[0] == 800
    assert beam.peak("t")[0] == 1000
    assert beam.samples[-1].m == 0


def test_concentrated_couple() -> None:
    beam = solve(4, SIMPLE, [Load(1, couple=400)])
    assert [r.fy for r in beam.reactions] == [100, -100]
    assert [s.m for s in beam.samples if s.x == 1] == [100, -300]
    assert beam.peak("m") == (-300, 1)


@pytest.mark.parametrize(
    ("supports", "reason", "degree"),
    [
        ([*SIMPLE, Support(2, "roller")], "redundant", 1),
        ([Support(0, "pin"), Support(0, "roller")], "unstable", 1),
        ([Support(1, "roller"), Support(2, "roller"), Support(3, "roller")], "unstable", 1),
        ([Support(0, "fixed"), Support(3, "fixed")], "redundant", 3),
        ([], "unstable", 0),
    ],
)
def test_bad_restraints(supports: list[Support], reason: str, degree: int) -> None:
    with pytest.raises(BeamError) as err:
        solve(4, supports, [Load(1, fy=-10)])
    assert err.value.message_key == "beam." + reason
    assert err.value.params["degree"] == degree


@pytest.mark.parametrize("length", [0, -1, math.inf, math.nan])
def test_bad_length(length: float) -> None:
    with pytest.raises(BeamError):
        solve(length, SIMPLE, [])


def test_bad_loads() -> None:
    with pytest.raises(BeamError):
        solve(4, SIMPLE, [Load(5)])
    with pytest.raises(BeamError):
        solve(4, SIMPLE, [], [Uniform(1, 1, -1)])
    with pytest.raises(BeamError):
        solve(4, SIMPLE, [Load(0, fx=math.nan)])


@given(st.integers(1, 999), st.integers(-100000, 100000))
def test_off_center(x: int, force: int) -> None:
    result = solve(1000, [Support(0, "pin"), Support(1000, "roller")], [Load(x, fy=-force)])
    assert result.reactions[1].fy == pytest.approx(force * x / 1000)
    assert result.peak("m")[0] == pytest.approx(force * x * (1000 - x) / 1000)


def test_overhang_and_right_clamp() -> None:
    result = solve(6, SIMPLE, [Load(6, fy=-200)])
    assert [r.fy for r in result.reactions] == [-100, 300]
    assert result.peak("m") == (-400, 4)
    right = solve(4, [Support(4, "fixed")], [], [Uniform(0, 4, -250)])
    assert right.reactions == (Load(4, 0, 1000, -2000),)
    assert right.peak("m") == (-2000, 4)
    assert right.samples[-1].t == 0
    assert right.samples[-1].m == 0
