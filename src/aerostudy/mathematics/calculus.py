"""Bounded real calculus and constant-coefficient initial value problems.

Only the local grammar constructs symbolic objects. No generated source or CAS
string parser. Integrals use polynomial rules and a finite integration-by-parts
recurrence. Differential equations start at x=0 and are checked with RK4.
"""

import math
from dataclasses import dataclass
from importlib import import_module
from typing import Any

from aerostudy.mathematics.expressions import Expression, ExpressionError, parse

ARITY = {
    "derivative": 1,
    "primitive": 1,
    "integral": 3,
    "double": 5,
    "curve": 6,
    "ode1": 4,
    "ode2": 6,
}


@dataclass(frozen=True)
class Result:
    exact: str
    latex: str
    approximate: float | None = None
    rk4: float | None = None
    trajectory: tuple[tuple[float, float], ...] = ()
    decimals: str = ""


def _unsupported() -> ExpressionError:
    return ExpressionError(message_key="calc.unsupported")


def _limit() -> ExpressionError:
    return ExpressionError(message_key="calc.limit")


def real_number(value: Any) -> float:
    if value.free_symbols or value.is_real is False:
        raise _unsupported()
    try:
        result = float(value.evalf(20))
    except (TypeError, OverflowError, ValueError) as error:
        raise _limit() from error
    if not math.isfinite(result):
        raise _limit()
    return result


def _budget(node: Expression) -> tuple[int, int]:
    """Bound expanded degree and term count before materializing any power."""
    if not node.args:
        if len(node.op) > 12:
            raise _limit()
        return 1, 1
    degree, count = _budget(node.args[0])
    if len(node.args) == 2:
        other, terms = _budget(node.args[1])
        if node.op == "^":
            exponent = node.args[1]
            if exponent.args or exponent.op not in "12345678" or len(exponent.op) != 1:
                raise _limit()
            degree *= int(exponent.op)
            count **= int(exponent.op)
        elif node.op in {"*", "/"}:
            degree += other
            count *= terms
        else:
            degree = max(degree, other)
            count += terms
    if degree > 8 or count > 128:
        raise _limit()
    return degree, count


def symbolic(sp: Any, source: str, names: str = "", functions: bool = False) -> Any:
    if len(source) > 128:
        raise _limit()
    tree = parse(source)
    _budget(tree)

    def visit(node: Expression, allow: bool) -> Any:
        op = node.op
        if not node.args:
            if op == names == "i":
                return sp.I
            if op == "pi":
                return sp.pi
            if len(op) == 1 and op in names:
                return sp.Symbol(op, real=True)
            if op[0].isdigit():
                return sp.Rational(op)
            raise _unsupported()
        if op in {"sin", "cos", "exp"} and allow:
            argument = visit(node.args[0], False)
            if (
                not argument.free_symbols
                or not argument.diff(next(iter(argument.free_symbols))).is_number
            ):
                raise _unsupported()
            return getattr(sp, op)(argument)
        left = visit(node.args[0], allow)
        if op == "group" or (op == "+" and len(node.args) == 1):
            return left
        if op == "-" and len(node.args) == 1:
            return -left
        if len(node.args) != 2:
            raise _unsupported()
        right = visit(node.args[1], allow)
        match op:
            case "+":
                return left + right
            case "-":
                return left - right
            case "*":
                return left * right
            case "/":
                if not right.is_Rational and not (
                    names == "i" and all(c.is_Rational for c in right.as_real_imag())
                ):
                    raise _unsupported()
                if not right:
                    raise ExpressionError(message_key="math.zero")
                return left / right
            case "^":
                return left**right
            case _:
                raise _unsupported()

    return visit(tree, functions)


def _primitive(sp: Any, expr: Any, var: Any) -> Any:
    """Integrate expanded terms, lowering the polynomial degree on each pass."""
    total = sp.S.Zero
    for term in sp.Add.make_args(sp.expand(expr)):
        constant, part = term.as_independent(var, as_Add=False)
        power = part.as_powers_dict().get(var, 0)
        if power not in range(33):
            raise _limit()
        rest = part / var**power
        if rest == 1:
            total += constant * var ** (power + 1) / (power + 1)
            continue
        if rest.func not in (sp.sin, sp.cos, sp.exp):
            # A product of powers of sin(t) and cos(t) on a parametrized curve.
            factors = rest.as_powers_dict()
            if power or not set(factors).issubset({sp.sin(var), sp.cos(var)}):
                raise _unsupported()
            trig: Any = import_module("sympy.integrals.trigonometry")
            primitive = trig.trigintegrate(rest, var)
            if primitive is None or primitive.has(sp.Integral):
                raise _unsupported()
            total += constant * primitive
            continue
        arg = rest.args[0]
        slope = arg.diff(var)
        if not slope.is_number or not slope:
            raise _unsupported()
        for n in range(int(power), -1, -1):
            if rest.func == sp.sin:
                rest = sp.cos(arg)
                constant = -constant / slope
            elif rest.func == sp.cos:
                rest = sp.sin(arg)
                constant /= slope
            else:
                constant /= slope
            total += constant * var**n * rest
            constant *= -n
    return total


def _definite(sp: Any, expr: Any, var: Any, low: Any, high: Any) -> Any:
    primitive = _primitive(sp, expr, var)
    return primitive.subs(var, high) - primitive.subs(var, low)


def _rk4(
    a: float, b: float, c: float, y: float, v: float, end: float, first: bool
) -> tuple[tuple[float, float], ...]:
    """Fixed-step classical RK4 on (y, y') or y alone."""

    def rate(u: float, w: float) -> tuple[float, float]:
        return (c - a * u, 0.0) if first else (w, c - a * w - b * u)

    steps = 1024
    h = end / steps
    points = [(0.0, y)]
    for i in range(1, steps + 1):
        k1, l1 = rate(y, v)
        k2, l2 = rate(y + h * k1 / 2, v + h * l1 / 2)
        k3, l3 = rate(y + h * k2 / 2, v + h * l2 / 2)
        k4, l4 = rate(y + h * k3, v + h * l3)
        y += h * (k1 + 2 * k2 + 2 * k3 + k4) / 6
        v += h * (l1 + 2 * l2 + 2 * l3 + l4) / 6
        if i % 4 == 0:
            points.append((i * h, y))
    return tuple(points)


def _ode(sp: Any, x: Any, first: bool, inputs: list[Any]) -> Result:
    if first:
        a, c, y, end = inputs
        b = v = sp.S.Zero
    else:
        a, b, c, y, v, end = inputs
    if any(not q.is_Rational or abs(q) > 100 for q in (a, b, c, y, v)):
        raise _unsupported()
    target = real_number(end)
    if abs(target) * max(1, abs(float(a)), math.sqrt(abs(float(b)))) > 20:
        raise _limit()
    if first:
        formula = y + c * x if not a else c / a + (y - c / a) * sp.exp(-a * x)
    elif not b:
        if not a:
            formula = y + v * x + c * x**2 / 2
        else:
            formula = y + c * x / a + (v - c / a) * (1 - sp.exp(-a * x)) / a
    else:
        shift = c / b
        u = y - shift
        r = -a / 2
        delta = r**2 - b
        w = v - r * u
        if not delta:
            basis = u + w * x
        elif delta < 0:
            freq = sp.sqrt(-delta)
            basis = u * sp.cos(freq * x) + w * sp.sin(freq * x) / freq
        else:
            freq = sp.sqrt(delta)
            basis = u * sp.cosh(freq * x) + w * sp.sinh(freq * x) / freq
        formula = shift + sp.exp(r * x) * basis
    reference = real_number(formula.subs(x, end))
    points = _rk4(float(a), float(b), float(c), float(y), float(v), target, first)
    numerical = points[-1][1]
    if not math.isclose(numerical, reference, rel_tol=1e-7, abs_tol=1e-9):
        raise ExpressionError(message_key="calc.disagreement")
    return Result(
        str(formula), "y(x) = " + sp.latex(formula), reference, numerical, points if target else ()
    )


def calculate(kind: str, *args: str) -> Result:
    """Integrate x first in doubles. Curve input is P, Q, x(t), y(t), start, end."""
    if ARITY.get(kind) != len(args):
        raise _unsupported()
    sp: Any = import_module("sympy")
    x, y, t = sp.symbols("x y t", real=True)
    if kind in {"ode1", "ode2"}:
        return _ode(sp, x, kind == "ode1", [symbolic(sp, a) for a in args])
    if kind == "curve":
        p, q = (symbolic(sp, a, "xy") for a in args[:2])
        u, v = (symbolic(sp, a, "t", True) for a in args[2:4])
        if max(sp.Poly(f, x, y).total_degree() for f in (p, q)) > 3:
            raise _limit()
        if max(len(sp.Add.make_args(sp.expand(f))) for f in (u, v)) > 4:
            raise _limit()
        path = {x: u, y: v}
        integrand = p.subs(path) * u.diff(t) + q.subs(path) * v.diff(t)
        low, high = symbolic(sp, args[4]), symbolic(sp, args[5])
        value = _definite(sp, integrand, t, low, high)
        display = sp.Integral(integrand, (t, low, high))
    elif kind == "double":
        integrand = symbolic(sp, args[0], "xy")
        low, high = (symbolic(sp, a, "y") for a in args[1:3])
        if max(sp.Poly(f, y).degree() for f in (low, high)) > 2:
            raise _limit()
        inner = _definite(sp, integrand, x, low, high)
        start, end = symbolic(sp, args[3]), symbolic(sp, args[4])
        value = _definite(sp, inner, y, start, end)
        display = sp.Integral(integrand, (x, low, high), (y, start, end))
    else:
        f = symbolic(sp, args[0], "x", True)
        if kind == "derivative":
            value = f.diff(x)
            return Result(
                str(value), sp.latex(sp.Derivative(f, x, evaluate=False)) + " = " + sp.latex(value)
            )
        if kind == "primitive":
            value = _primitive(sp, f, x)
            return Result(
                str(value) + " + C", sp.latex(sp.Integral(f, x)) + " = " + sp.latex(value) + " + C"
            )
        low, high = symbolic(sp, args[1]), symbolic(sp, args[2])
        value = _definite(sp, f, x, low, high)
        display = sp.Integral(f, (x, low, high))
    return Result(str(value), sp.latex(display) + " = " + sp.latex(value), real_number(value))
