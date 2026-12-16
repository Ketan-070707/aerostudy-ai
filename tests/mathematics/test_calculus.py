import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.mathematics.calculus import calculate
from aerostudy.mathematics.expressions import ExpressionError


def test_derivative_and_primitive() -> None:
    assert calculate("derivative", "x² sin(x)").exact == "x**2*cos(x) + 2*x*sin(x)"
    assert calculate("derivative", "sin(2x)").exact == "2*cos(2*x)"
    assert calculate("primitive", "3x²").exact == "x**3 + C"
    assert calculate("primitive", "cos(x)").exact == "sin(x) + C"
    assert calculate("primitive", "x*exp(x)").exact == "x*exp(x) - exp(x) + C"


@pytest.mark.parametrize(
    ("args", "expected", "value"),
    [
        (("integral", "sin(x)", "0", "pi"), "2", 2),
        (("integral", "sin(x)", "π", "0"), "-2", -2),
        (("integral", "2x", "-1", "-1"), "0", 0),
        (("integral", "exp(2x)", "0", "1"), "-1/2 + exp(2)/2", (math.exp(2) - 1) / 2),
        (("double", "xy", "0", "1", "0", "1"), "1/4", 0.25),
        (("double", "1", "0", "1-y", "0", "1"), "1/2", 0.5),
        (("curve", "-y", "x", "cos(t)", "sin(t)", "0", "2pi"), "2*pi", 2 * math.pi),
        (("curve", "-y", "x", "sin(t)", "cos(t)", "0", "2pi"), "-2*pi", -2 * math.pi),
        (("curve", "x", "y", "t", "t²", "0", "1"), "1", 1),
    ],
)
def test_integrals(args: tuple[str, ...], expected: str, value: float) -> None:
    result = calculate(*args)
    assert result.exact == expected
    assert result.approximate == pytest.approx(value)


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        (("ode1", "1", "0", "1", "1"), math.exp(-1)),
        (("ode1", "0", "2", "1", "-2"), -3),
        (("ode1", "2", "4", "2", "1"), 2),
        (("ode2", "0", "1", "0", "0", "1", "pi/2"), 1),
        (("ode2", "2", "1", "0", "1", "0", "1"), 2 / math.e),
        (("ode2", "0", "-1", "0", "1", "0", "1"), math.cosh(1)),
        (("ode2", "0", "0", "2", "1", "3", "2"), 11),
        (("ode2", "1", "0", "1", "0", "0", "1"), math.exp(-1)),
        (("ode2", "0", "2", "4", "2", "0", "1"), 2),
    ],
)
def test_ode(args: tuple[str, ...], expected: float) -> None:
    result = calculate(*args)
    assert result.approximate == pytest.approx(expected, abs=1e-9)
    assert result.rk4 == pytest.approx(expected, abs=1e-8)
    assert len(result.trajectory) == 257
    assert result.trajectory[-1][1] == result.rk4


def test_course_ode() -> None:
    assert calculate("ode1", "1", "0", "1", "2").exact == "exp(-x)"


@pytest.mark.parametrize(
    "args",
    [
        ("integral", "1/x", "-1", "1"),
        ("primitive", "1/0"),
        ("integral", "y", "0", "1"),
        ("derivative", "x=1"),
        ("double", "x", "0", "x", "0", "1"),
        ("curve", "x", "y", "x", "sin(t)", "0", "1"),
        ("ode1", "x", "1", "0", "0"),
        ("ode2", "2", "3"),
        ("integral", "x^999999", "0", "1"),
        ("primitive", "sin(exp(x))"),
        ("primitive", "(x^8)^8"),
        ("unknown", "0"),
    ],
)
def test_invalid(args: tuple[str, ...]) -> None:
    with pytest.raises(ExpressionError):
        calculate(*args)


@settings(max_examples=20, deadline=None)
@given(st.integers(-5, 5), st.integers(-5, 5), st.integers(1, 6))
def test_power_rule(a: int, b: int, n: int) -> None:
    assert calculate("integral", f"x^{n}", str(a), str(b)).approximate == pytest.approx(
        (b ** (n + 1) - a ** (n + 1)) / (n + 1)
    )


def test_zero_length_and_failed_numeric_check() -> None:
    initial = calculate("ode1", "1", "0", "7", "0")
    assert initial.approximate == initial.rk4 == 7
    assert not initial.trajectory
    with pytest.raises(ExpressionError) as error:
        calculate("ode2", "100", "0", "1", "0", "1", "2")
    assert error.value.message_key == "calc.limit"
