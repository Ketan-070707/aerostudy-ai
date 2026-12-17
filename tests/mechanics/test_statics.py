import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mechanics.statics import StaticsError, Torsor, Vector, equilibrium, vec

ORIGIN = vec()
X = vec(1)
Y = vec(0, 1)
Z = vec(0, 0, 1)


def test_velocity_and_force_transport() -> None:
    spin = Torsor(ORIGIN, Z, Y)
    assert spin.at(vec(2)).moment == vec(0, 3)
    load = Torsor(vec(2), vec(0, -10000))
    assert load.at(ORIGIN).moment == vec(0, 0, -20000)
    assert spin.comoment(load) == -30000
    assert (load + Torsor(ORIGIN, Y)).at(ORIGIN) == Torsor(ORIGIN, vec(0, -9999), vec(0, 0, -20000))
    assert Torsor(X, Y, vec(0, 3)).automoment == 3


vectors = st.builds(vec, st.integers(-100, 100), st.integers(-100, 100), st.integers(-100, 100))


@given(vectors, vectors, vectors, vectors)
def test_invariants(a: Vector, b: Vector, r: Vector, m: Vector) -> None:
    t = Torsor(a, r, m)
    u = Torsor(b, Y, Z)
    assert t.at(b).at(a) == t
    assert t.at(b).automoment == t.automoment
    assert t.comoment(u) == u.comoment(t) == t.at(ORIGIN).comoment(u.at(ORIGIN))


@pytest.mark.parametrize(("force", "reaction"), [(10000, 5000), (20000, 10000), (-12, -6)])
def test_two_supports(force: int, reaction: int) -> None:
    load = Torsor(vec(2), vec(0, -force))
    assert equilibrium(
        [load], [Torsor(ORIGIN, X), Torsor(ORIGIN, Y), Torsor(vec(4), Y)]
    ).values == (
        0,
        reaction,
        reaction,
    )
    assert not equilibrium([load]).balanced
    assert equilibrium([load, Torsor(vec(2), vec(0, force))]).balanced


def test_cantilever() -> None:
    assert equilibrium(
        [Torsor(vec(2), vec(0, -1000))], [Torsor(ORIGIN, Y), Torsor(ORIGIN, ORIGIN, Z)]
    ).values == (
        1000,
        2000,
    )


def test_degenerate_cases() -> None:
    for key, loads, unknowns in [
        ("dependent", [Torsor(ORIGIN, Y)], [Torsor(ORIGIN, Y)] * 2),
        ("incompatible", [Torsor(ORIGIN, X)], [Torsor(ORIGIN, Y)]),
        ("empty", [], []),
    ]:
        with pytest.raises(StaticsError) as err:
            equilibrium(loads, unknowns)
        assert err.value.message_key == "mech." + key
    with pytest.raises(StaticsError):
        vec(float("nan"))


def test_all_six_components_at_offset() -> None:
    a = vec(1, 2, -3)
    loads = [Torsor(a, vec(1, 2, 3), vec(4, 5, 6))]
    reactions = [Torsor(a, axis) for axis in (X, Y, Z)]
    reactions.extend(Torsor(a, ORIGIN, axis) for axis in (X, Y, Z))
    result = equilibrium(loads, reactions)
    assert result.balanced
    assert result.values == (-1, -2, -3, -4, -5, -6)


def test_decimal_balance() -> None:
    assert equilibrium([Torsor(ORIGIN, vec(f)) for f in (0.1, 0.2, -0.3)]).balanced
    assert not equilibrium([Torsor(ORIGIN, vec(1e-12))]).balanced
