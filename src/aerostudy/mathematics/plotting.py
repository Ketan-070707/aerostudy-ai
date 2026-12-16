"""Sample real functions from the bounded expression tree, without evaluating code."""

from dataclasses import dataclass
from typing import Any

from aerostudy.mathematics.expressions import Expression, ExpressionError, parse


@dataclass(frozen=True)
class Samples:
    x: list[float]
    y: list[float]
    breaks: list[int]  # Start indices of new branches, excluding the first.


def sample(source: str, lower: str, upper: str) -> Samples:
    import numpy as np

    try:
        a, b = (float(value.replace(",", ".")) for value in (lower, upper))
        if not (-1e6 <= a < b <= 1e6 and b - a >= 1e-6):
            raise ValueError
    except ValueError as exc:
        raise ExpressionError("Invalid x interval", message_key="plot.bounds") from exc

    x = np.linspace(a, b, 1001)
    cuts = np.zeros(len(x) - 1, dtype=bool)
    functions = {
        "sin": np.sin,
        "cos": np.cos,
        "tan": np.tan,
        "sqrt": np.sqrt,
        "ln": np.log,
        "exp": np.exp,
    }
    binary = {"+": np.add, "-": np.subtract, "*": np.multiply, "/": np.divide, "^": np.power}

    def evaluate(node: Expression) -> Any:
        op = node.op
        if not node.args:
            if op == "x":
                return x
            if op == "pi" or op[0].isdigit():
                return np.full_like(x, np.pi if op == "pi" else float(op))
            raise ExpressionError("Unexpected variable", message_key="plot.variable")
        left = evaluate(node.args[0])
        if op == "group":
            return left
        if op == "tan":
            cosine = np.cos(left)
            cuts[:] |= np.signbit(cosine[:-1]) != np.signbit(cosine[1:])
            result = np.where(np.abs(cosine) < 1e-14, np.nan, np.tan(left))
        elif op in functions:
            result = functions[op](left)
        elif len(node.args) == 1:
            result = -left if op == "-" else left
        else:
            right = evaluate(node.args[1])
            if op == "/" or op == "^":
                base = right if op == "/" else left
                crossing = np.signbit(base[:-1]) != np.signbit(base[1:])
                if op == "^":
                    crossing &= (right[:-1] < 0) | (right[1:] < 0)
                cuts[:] |= crossing
            result = binary[op](left, right)
            if op == "^":
                result = np.where((left == 0) & (right == 0), np.nan, result)
            result = np.where(np.isfinite(right), result, np.nan)
        return np.where(np.isfinite(left) & np.isfinite(result), result, np.nan)

    expr = parse(source)
    if expr.op == "=":
        if expr.args[0].op != "y":
            raise ExpressionError("Expected y = f(x)", message_key="plot.variable")
        expr = expr.args[1]
    with np.errstate(all="ignore"):
        y = evaluate(expr)
    valid = np.flatnonzero(np.isfinite(y) & (np.abs(y) <= 1e12))
    gaps = (np.diff(valid) != 1) | cuts[valid[:-1]]
    if not np.any(~gaps):
        raise ExpressionError("No drawable interval", message_key="plot.empty")
    return Samples(x[valid].tolist(), y[valid].tolist(), (np.flatnonzero(gaps) + 1).tolist())
