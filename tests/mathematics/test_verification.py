import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.verification import recompute


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("2 + 3 \u00d7 4 = 14", "14"),
        ("0,1 + 0,2 = 3/10", "3/10"),
        ("1/2 = 2/4 = 0.5", "1/2"),
        (r"\frac{1}{2}+\frac{1}{4}=\frac{3}{4}", "3/4"),
        (r"2^{3} \cdot (5-2) = 24", "24"),
        (r"\sqrt{81} = 9", "9"),
        ("-2² = -4", "-4"),
    ],
)
def test_match(text: str, value: str) -> None:
    check = recompute(text)
    assert check.matched and check.values[0] == value


def test_comparison_is_exact_and_checks_all_steps() -> None:
    assert not recompute("1/3 = 0.3333333333").matched
    assert not recompute("5+2=9=7").matched
    assert not recompute("2+2").matched
    assert not recompute("5=5").matched
    assert recompute("2+2=5").values == ("4", "5")


@pytest.mark.parametrize(
    "text",
    [
        "x=x",
        "2 m + 3 m = 5 m",
        "4/0=4",
        "2^99999=1",
        "1=1<2",
        "2**3=8",
        r"\href{https://bad}{2+2=4}",
        "__import__('os')",
        "2/3(4)=8/3",
        r"2\frac{1}{2}=1",
        "3≈3",
        "2+2=4=4/0",
        r"\sqrt{-1}=0",
        "1=1" + " " * 512,
    ],
)
def test_no_false_verification(text: str) -> None:
    with pytest.raises(ExpressionError):
        recompute(text)


@settings(max_examples=30, deadline=None)
@given(st.integers(-10000, 10000), st.integers(-100, 100))
def test_integer_product(a: int, b: int) -> None:
    assert recompute(f"({a})*({b})={a * b}").matched
    assert not recompute(f"({a})*({b})={a * b + 1}").matched
