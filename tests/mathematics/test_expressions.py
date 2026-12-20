import pytest
from hypothesis import given
from hypothesis import strategies as st

from aerostudy.mathematics.expressions import ExpressionError, exact, parse


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("2x", r"2 \cdot x"),
        ("xy", r"x \cdot y"),
        ("2π", r"2 \cdot \pi"),
        ("2(x+1)", r"2 \cdot \left(x + 1\right)"),
        ("(x+1)(x-1)", r"\left(x + 1\right) \cdot \left(x - 1\right)"),
        ("x² sin(x)", r"x^{2} \cdot \sin\left(x\right)"),
        ("sqrt(x^2+1)", r"\sqrt{x^{2} + 1}"),
        ("x + y = 3", "x + y = 3"),
        ("2^3^2", "2^{3^{2}}"),
        ("-x^2", "-x^{2}"),
        ("x/(2y)", r"\frac{x}{\left(2 \cdot y\right)}"),
    ],
)
def test_preview(source: str, expected: str) -> None:
    assert parse(source).latex() == expected


@pytest.mark.parametrize(
    "source",
    [
        "",
        "2+",
        "(x",
        ")",
        "()",
        "x==1",
        "x=y=z",
        "2 3",
        "1.2.3",
        "sqrt()",
        "sin x",
        "exec(1)",
        "__import__('os')",
        "x.attr",
        "[1]",
        "1;2",
        "1" * 101,
        "(" * 60 + "x" + ")" * 60,
        "x+" * 200 + "x",
        "x" * 1100,
    ],
)
def test_rejected(source: str) -> None:
    with pytest.raises(ExpressionError):
        parse(source)


@pytest.mark.parametrize(
    ("text", "answer"),
    [
        ("-2^2", "-4"),
        ("(-2)^2", "4"),
        ("2^3^2", "512"),
        ("2^-3", "1/8"),
        ("1/2+1/3", "5/6"),
        ("0,1+0.2", "3/10"),
        ("2(3+4)", "14"),
        ("6÷2\u00d73", "9"),
    ],
)
def test_exact(text: str, answer: str) -> None:
    assert exact(parse(text)) == answer


@pytest.mark.parametrize("text", ["0/0", "0^-1", "0^0", "2^10000000", "2^2^100", "2^(1/2)", "x+1"])
def test_domain(text: str) -> None:
    with pytest.raises(ExpressionError):
        exact(parse(text))


@given(st.integers(-10000, 10000), st.integers(1, 1000))
def test_round_trip(n: int, d: int) -> None:
    assert exact(parse(f"({n}/{d})*{d}")) == str(n)
