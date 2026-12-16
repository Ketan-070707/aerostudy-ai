"""Checked one-dimensional extrema and interpolation on rational nodes."""

import itertools
import math
from collections.abc import Callable
from importlib import import_module
from typing import Any

from aerostudy.mathematics.calculus import Result, real_number, symbolic
from aerostudy.mathematics.expressions import ExpressionError


def _rational(sp: Any, source: str) -> Any:
    v = symbolic(sp, source)
    if not v.is_Rational or abs(v) > 100000 or v.q > 100000:
        raise ExpressionError(message_key="tools.data")
    return v


def _checked(exact: Any, estimate: float) -> float:
    reference = real_number(exact)
    if not math.isclose(estimate, reference, rel_tol=1e-8, abs_tol=1e-9):
        raise ExpressionError(message_key="tools.unstable")
    return estimate


def _plot(low: float, high: float, fn: Callable[[float], float]) -> tuple[tuple[float, float], ...]:
    points: list[tuple[float, float]] = []
    for i in range(201):
        x = low + (high - low) * i / 200
        y = float(fn(x))
        if not math.isfinite(y):
            raise ExpressionError(message_key="tools.unstable")
        points.append((x, y))
    return tuple(points)


def _extremum(sp: Any, kind: str, source: str, left: str, right: str) -> Result:
    optimize: Any = import_module("scipy.optimize")
    x = sp.Symbol("x", real=True)
    lo, hi = _rational(sp, left), _rational(sp, right)
    if lo >= hi:
        raise ExpressionError(message_key="tools.interval")
    poly = sp.Poly(symbolic(sp, source, "x"), x)
    if poly.degree() > 3 or any(
        not c.is_Rational or abs(c) > 100000 or c.q > 100000 for c in poly.all_coeffs()
    ):
        raise ExpressionError(message_key="tools.polynomial")
    sign = 1 if kind == "minimum" else -1
    critical = [r for r in poly.diff().real_roots() if lo < r < hi] if poly.degree() > 1 else []
    nodes = [lo, *critical, hi]
    best = min(nodes, key=lambda v: sign * poly.eval(v))
    value = poly.eval(best)
    coeff = [float(c) for c in poly.all_coeffs()]

    def evaluate(point: float) -> float:
        y = 0.0
        for c in coeff:
            y = y * point + c
        return y

    def objective(t: float) -> float:
        return sign * evaluate(t)

    # Compare both endpoints and a bounded search around each stationary point.
    bounds = [
        float(lo),
        *(float((a + b) / 2) for a, b in itertools.pairwise(critical)),
        float(hi),
    ]
    estimates = [evaluate(float(lo)), evaluate(float(hi))]
    for a, b in itertools.pairwise(bounds):
        result = optimize.minimize_scalar(
            objective, bounds=(a, b), method="bounded", options={"xatol": 1e-12}
        )
        if not result.success:
            raise ExpressionError(message_key="tools.unstable")
        estimates.append(sign * float(result.fun))
    estimate = _checked(value, min(estimates, key=lambda y: sign * y))
    pair = sp.Tuple(best, value)
    return Result(
        str(pair),
        rf"(x, f(x))={sp.latex(pair)}",
        decimals=f"({float(best):.9g}; {estimate:.9g})",
        trajectory=_plot(float(lo), float(hi), evaluate),
    )


def _natural(sp: Any, xs: list[Any], ys: list[Any], at: Any) -> Any:
    """Natural cubic via exact nodal second derivatives, independent of SciPy."""
    n = len(xs)
    matrix = sp.eye(n)
    rhs = sp.zeros(n, 1)
    for i in range(1, n - 1):
        a, b = xs[i] - xs[i - 1], xs[i + 1] - xs[i]
        matrix[i, i - 1] = a
        matrix[i, i] = 2 * (a + b)
        matrix[i, i + 1] = b
        rhs[i] = 6 * ((ys[i + 1] - ys[i]) / b - (ys[i] - ys[i - 1]) / a)
    m = matrix.inv() * rhs
    j = next(k for k in range(1, n) if xs[k] >= at)
    width = xs[j] - xs[j - 1]
    u = (xs[j] - at) / width
    v = 1 - u
    return u * ys[j - 1] + v * ys[j] + width**2 * ((u**3 - u) * m[j - 1] + (v**3 - v) * m[j]) / 6


def numerical(sp: Any, kind: str, first: str, second: str, point: str) -> Result:
    if kind in {"minimum", "maximum"}:
        return _extremum(sp, kind, first, second, point)
    interpolate: Any = import_module("scipy.interpolate")
    raw = first.split(";")
    if not 2 <= len(raw) <= 10 or len(raw) != len(second.split(";")):
        raise ExpressionError(message_key="tools.nodes")
    xs = [_rational(sp, v) for v in raw]
    ys = [_rational(sp, v) for v in second.split(";")]
    at = _rational(sp, point)
    if any(b <= a for a, b in itertools.pairwise(xs)) or not xs[0] <= at <= xs[-1]:
        raise ExpressionError(message_key="tools.nodes")
    xdata, ydata = list(map(float, xs)), list(map(float, ys))
    if kind == "lagrange":
        x = sp.Symbol("x", real=True)
        poly = sp.expand(
            sum(
                yi * sp.prod((x - xj) / (xi - xj) for xj in xs if xj != xi)
                for xi, yi in zip(xs, ys, strict=True)
            )
        )
        value = poly.subs(x, at)
        fn = interpolate.BarycentricInterpolator(xdata, ydata, rng=0)
        formula = rf"P(x)={sp.latex(poly)}\quad P({sp.latex(at)})={sp.latex(value)}"
    else:
        value = _natural(sp, xs, ys, at)
        fn = interpolate.CubicSpline(xdata, ydata, bc_type="natural")
        formula = rf"S({sp.latex(at)})={sp.latex(value)}"
    estimate = _checked(value, float(fn(float(at))))
    return Result(str(value), formula, estimate, trajectory=_plot(xdata[0], xdata[-1], fn))
