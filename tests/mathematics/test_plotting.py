import math

import pytest

from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.plotting import sample


def test_plot_real_values() -> None:
    data = sample("y=2sin(πx)+x²", "-0,5", "0.5")
    assert len(data.x) == 1001 and not data.breaks
    assert data.y == pytest.approx([2 * math.sin(math.pi * x) + x * x for x in data.x])
    assert sample("sqrt(x)", "-1", "1").x[0] == 0
    assert sample("3", "0", "1").y == [3] * 1001


@pytest.mark.parametrize("expr", ["1/x", "1/(x-0.001)", "x^(-1)", "tan(x+1)", "ln(x²)"])
def test_split_at_poles(expr: str) -> None:
    data = sample(expr, "-1", "1")
    assert len(data.breaks) == 1
    assert all(map(math.isfinite, data.y))


@pytest.mark.parametrize(
    ("expr", "a", "b"),
    [
        ("x", "1", "1"),
        ("x", "nan", "2"),
        ("x", "2", "1"),
        ("x", "0", "1000001"),
        ("t", "0", "1"),
        ("x=2", "0", "1"),
        ("1/0", "0", "1"),
        ("sqrt(x)", "-1", "0"),
        ("exp(1000)", "0", "1"),
        ("__import__('os')", "0", "1"),
    ],
)
def test_bad_plot(expr: str, a: str, b: str) -> None:
    with pytest.raises(ExpressionError):
        sample(expr, a, b)
