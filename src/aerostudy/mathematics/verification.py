"""Recompute bounded arithmetic claims. No prose, code or CAS text evaluation."""

import re
from dataclasses import dataclass
from fractions import Fraction
from math import isqrt

from aerostudy.mathematics.expressions import MAX_LENGTH, Expression, ExpressionError, exact, parse


@dataclass(frozen=True)
class Check:
    values: tuple[str, ...]
    calculation: bool

    @property
    def matched(self) -> bool:
        return self.calculation and len(self.values) > 1 and len(set(self.values)) == 1


def _plain(text: str) -> str:
    # Only complete, supported commands may be transformed. Never drop an
    # unrecognized prefix or suffix, even if an inner equality is valid.
    s = re.sub(r"\\(?:times|cdot)(?![A-Za-z])", "*", text)
    s = re.sub(r"\\div(?![A-Za-z])", "/", s)
    s = s.replace(r"\left(", "(").replace(r"\right)", ")")
    for _ in range(16):
        previous = s
        s = re.sub(r"\\(?:d?frac)\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"((\1)/(\2))", s)
        s = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", s)
        s = re.sub(r"\^\s*\{([^{}]+)\}", r"^(\1)", s)
        if previous == s:
            break
    if re.search(r"[0-9²³)]\s*(?:\(|sqrt)|\)\s*\d", s):
        raise ExpressionError("Implicit products are ambiguous", message_key="verify.unsupported")
    return s


def _roots(expr: Expression) -> Expression:
    args = tuple(_roots(a) for a in expr.args)
    if expr.op != "sqrt":
        return Expression(expr.op, args)
    q = Fraction(exact(args[0]))
    if q >= 0:
        n, d = isqrt(q.numerator), isqrt(q.denominator)
        if n * n == q.numerator and d * d == q.denominator:
            return Expression("/", (Expression(str(n)), Expression(str(d))))
    raise ExpressionError("No rational square root", message_key="verify.unsupported")


def _calculation(expr: Expression) -> bool:
    return len(expr.args) == 2 or expr.op == "sqrt" or any(map(_calculation, expr.args))


def recompute(text: str) -> Check:
    """Compare every term exactly. A bare answer has no claim to confirm."""
    if len(text) > MAX_LENGTH or text.count("=") > 7:
        raise ExpressionError("Claim too long", message_key="math.limit")
    parts = [parse(_plain(part)) for part in text.split("=")]
    values = tuple(exact(_roots(expr)) for expr in parts)
    return Check(values, any(map(_calculation, parts)))
