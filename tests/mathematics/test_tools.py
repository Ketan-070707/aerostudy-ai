import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.tools import compute


def test_spec_references() -> None:
    result = compute("complex", "(1+i)^2")
    assert result.exact.startswith("2*I")
    assert "pi/2" in result.exact and "exp" in result.exact and "cos" in result.exact
    assert compute("cross", "1;0;0", "0;1;0").exact == "(0, 0, 1)"
    series = compute("sum", "2")
    assert series.exact == "pi**2/6"
    assert series.approximate == pytest.approx(math.pi**2 / 6)


def test_complex_and_roots() -> None:
    assert compute("complex", "0").exact == "0"
    assert compute("roots", "0", "4").exact == "0"
    roots = compute("roots", "1", "4")
    assert roots.exact == "1; I; -1; -I"
    assert "-3*pi/4" in compute("complex", "-1-i").exact


def test_series_and_trig() -> None:
    assert compute("geometric", "3", "1/2").exact == "6"
    assert compute("sum", "4").exact == "pi**4/90"
    result = compute("taylor", "exp(x)", "0", "3", "1")
    assert result.approximate == pytest.approx(8 / 3)
    assert compute("taylor", "x^2", "2", "1", "3").approximate == 8
    assert compute("simplify", "sin(x)^2+cos(x)^2").exact == "1"
    assert compute("trig", "sin(x)=1/2").exact == "pi/6; 5*pi/6"
    assert compute("trig", "cos(x)=1").exact == "0"
    assert compute("trig", "sin(x)=2").exact == "∅"
    assert compute("trig", "tan(x)=1").exact == "pi/4; 5*pi/4"


def test_vector_fields() -> None:
    assert compute("gradient", "x²+y²+z²", "1;2;3").exact == "(2*x, 2*y, 2*z)"
    assert compute("divergence", "x;y;z", "0;0;0").exact == "3"
    assert compute("curl", "-y;x;0", "0;0;0").exact == "(0, 0, 2)"
    assert compute("dot", "1;2;3", "4;5;6").exact == "32"


def test_conventions() -> None:
    assert compute("rotate2", "1;0", "pi/2").exact == "(0, 1)"
    assert compute("rotate3", "1;0;0", "0;0;2", "pi/2").exact == "(0, 1, 0)"
    assert compute("cylindrical", "0;2;3").exact == "(2, pi/2, 3)"
    assert compute("spherical", "0;1;0").exact == "(1, pi/2, pi/2)"
    assert compute("fromCyl", "2;pi;3").exact == "(-2, 0, 3)"
    assert compute("fromSphere", "2;0;0").exact == "(0, 0, 2)"


def test_optimization_endpoints_and_turning_points() -> None:
    assert compute("minimum", "(x-2)^2+3", "-1", "4").exact == "(2, 3)"
    assert compute("maximum", "x^3-3x", "-2", "1").exact == "(-1, 2)"
    assert compute("minimum", "2x", "1", "2").exact == "(1, 2)"
    assert compute("maximum", "x^2", "0", "3").exact == "(3, 9)"


def test_interpolants() -> None:
    lagrange = compute("lagrange", "0;1;2", "0;1;4", "3/2")
    assert lagrange.approximate == pytest.approx(9 / 4)
    spline = compute("spline", "0;1;2", "0;1;0", "1/2")
    assert spline.approximate == pytest.approx(11 / 16)
    assert spline.trajectory[0] == (0, 0) and spline.trajectory[-1][1] == pytest.approx(0)


@pytest.mark.parametrize(
    "args",
    [
        ("complex", "__import__('os')"),
        ("roots", "1", "0"),
        ("sum", "1"),
        ("geometric", "1", "-1"),
        ("taylor", "exp(x)", "0", "999", "1"),
        ("simplify", "x^99999"),
        ("trig", "sin(x)=x"),
        ("dot", "1;0", "0;0;1"),
        ("rotate3", "1;0;0", "0;0;0", "1"),
        ("cylindrical", "0;0;1"),
        ("spherical", "0;0;0"),
        ("fromSphere", "-1;1;2"),
        ("fromSphere", "1;0;4"),
        ("minimum", "1/x", "-1", "1"),
        ("maximum", "x", "2", "1"),
        ("lagrange", "0;0", "0;1", "0"),
        ("spline", "1;2", "3;4", "0"),
        ("spline", "1;2", "1", "1"),
        ("gradient", "x+y", "0;0"),
        ("bad", "1"),
    ],
)
def test_bad_inputs(args: tuple[str, ...]) -> None:
    with pytest.raises(ExpressionError):
        compute(*args)


@settings(max_examples=20, deadline=None)
@given(st.integers(-20, 20), st.integers(-20, 20))
def test_quarter_turn(x: int, y: int) -> None:
    assert compute("rotate2", f"{x};{y}", "pi/2").exact == f"({-y}, {x})"


def test_branch_cuts_and_known_values() -> None:
    assert compute("complex", "1/(1+i)").exact.startswith("1/2 - I/2")
    assert compute("trig", "sin(x)=-1").exact == "3*pi/2"
    assert compute("trig", "cos(x)=-1").exact == "pi"
    assert compute("trig", "tan(x)=0").exact == "0; pi"
    assert compute("geometric", "2", "-1/2").exact == "4/3"
    assert compute("minimum", "x^3-2x", "0", "2").exact == "(sqrt(6)/3, -4*sqrt(6)/9)"
    assert compute("simplify", "sin(x)^2+cos(x)^2").approximate == 1


@settings(max_examples=15, deadline=None)
@given(
    st.lists(st.integers(-9, 9), min_size=3, max_size=3),
    st.lists(st.integers(-9, 9), min_size=3, max_size=3),
)
def test_cross_product_is_orthogonal(u: list[int], v: list[int]) -> None:
    first, second = (";".join(map(str, coords)) for coords in (u, v))
    product = compute("cross", first, second).exact.strip("()").replace(", ", ";")
    assert compute("dot", product, first).exact == "0"
    assert compute("dot", product, second).exact == "0"


@settings(max_examples=12, deadline=None)
@given(st.lists(st.integers(-10, 10), min_size=4, max_size=4), st.integers(0, 3))
def test_interpolation_reproduces_nodes(y: list[int], index: int) -> None:
    for kind in ("lagrange", "spline"):
        result = compute(kind, "0;1;2;3", ";".join(map(str, y)), str(index))
        assert result.approximate == pytest.approx(y[index])
