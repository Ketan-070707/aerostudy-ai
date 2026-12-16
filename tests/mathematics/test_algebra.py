from fractions import Fraction

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mathematics.algebra import MatrixReport, Solution, problem, solve
from aerostudy.mathematics.expressions import ExpressionError


def system(text: str) -> Solution:
    result = solve(problem(text))
    assert isinstance(result, Solution)
    return result


def matrix(text: str) -> MatrixReport:
    result = solve(problem(text))
    assert isinstance(result, MatrixReport)
    return result


def test_reference_and_steps() -> None:
    result = system("x+y=3; x-y=1")
    assert result.values == ("x = 2", "y = 1")
    assert result.kind == "unique"
    assert result.steps[0].rows == ((1, 1, 3), (1, -1, 1))
    assert result.steps[-1].rows == ((1, 0, 2), (0, 1, 1))
    assert result.steps[1].operation == "L2 ← L2 \u2212 L1"


def test_swap_and_fractions() -> None:
    result = system("y=1/3; 2(x+y)=1")
    assert result.values == ("x = 1/6", "y = 1/3")
    assert result.steps[1].operation == "L1 ↔ L2"
    assert system("0,1x=0.3").values == ("x = 3",)


def test_degenerate_and_rectangular() -> None:
    assert system("x+y=1; 2x+2y=3").kind == "none"
    free = system("x+2y=1;2x+4y=2")
    assert free.kind == "infinite" and free.free == ("y",)
    assert free.values == ("x = 1 \u2212 2y",)
    assert system("x=x").free == ("x",)
    assert system("x=x+1").kind == "none"
    assert system("x=3;2x=6").values == ("x = 3",)


def test_quadratic() -> None:
    assert system("(x-1)(x+2)=0").values == ("x = -2", "x = 1")
    assert system("x²=2").values == ("x = -sqrt(2)", "x = sqrt(2)")
    assert system("x²+1=0").values == ("x = -I", "x = I")
    assert system("(x-1)^2=0").values == ("x = 1",)


def test_reference_matrix() -> None:
    result = matrix("[2 1; 1 2]")
    assert result.rank == 2 and result.determinant == 3
    assert result.inverse == ((Fraction(2, 3), Fraction(-1, 3)), (Fraction(-1, 3), Fraction(2, 3)))
    assert {pair.value for pair in result.spectrum} == {"1", "3"}
    for pair in result.spectrum:
        a, b = map(Fraction, pair.vector)
        assert 2 * a + b == Fraction(pair.value) * a and a + 2 * b == Fraction(pair.value) * b


def test_singular_rectangular_and_complex() -> None:
    result = matrix("[1 2; 2 4]")
    assert result.rank == 1 and result.determinant == 0 and result.inverse is None
    assert matrix("[1 2 3; 0 1 2]").determinant is None
    assert len(matrix("[1 0;0 1]").spectrum) == 2
    assert {p.value for p in matrix("[0 -1;1 0]").spectrum} == {"-I", "I"}
    assert matrix("[1/2]").inverse == ((2,),)
    assert matrix("[0 1 0;1 0 0;0 0 1]").determinant == -1


@pytest.mark.parametrize(
    "text",
    [
        "x*y=1",
        "1/x=2",
        "x^3=1",
        "sin(x)=0",
        "x/0=1",
        "x=x;",
        "x=1;y",
        "[]",
        "[1 2;3]",
        "[x]",
        "[1/0]",
        "[1 2 3 4 5 6 7]",
        "x=2^99999",
        "x+y+z+a+b+c+d=2",
    ],
)
def test_invalid(text: str) -> None:
    with pytest.raises(ExpressionError):
        solve(problem(text))


@given(st.integers(-20, 20), st.integers(-20, 20))
def test_round_trip(x: int, y: int) -> None:
    result = system(f"2x+3y={2 * x + 3 * y};x-y={x - y}")
    assert result.values == (f"x = {x}", f"y = {y}")


def test_numeric_eigenpair_residuals() -> None:
    result = matrix("[0 -1 0; 1 0 0; 0 0 2]")
    assert result.approximate
    assert {complex(pair.value) for pair in result.spectrum} == {1j, -1j, 2}
    for pair in result.spectrum:
        x, y, z = map(complex, pair.vector)
        value = complex(pair.value)
        assert (-y, x, 2 * z) == pytest.approx((value * x, value * y, value * z), abs=1e-7)


def test_presentation_boundaries() -> None:
    assert problem("[2 1;1 2]").latex() == r"\begin{bmatrix}2 & 1 \\ 1 & 2\end{bmatrix}"
    assert problem("x=2;y=1").latex() == r"\begin{gathered}x = 2 \\ y = 1\end{gathered}"
    assert not problem("x+1").calculable
    assert system("3x²-2x+1=0").kind == "roots"
    assert system("x^2=1/9").values == ("x = -1/3", "x = 1/3")
