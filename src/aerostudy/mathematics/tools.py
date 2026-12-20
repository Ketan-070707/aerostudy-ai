"""Exact complex, series, trigonometric and Euclidean tools. Angles are radians."""

import re
from importlib import import_module
from typing import Any

from aerostudy.mathematics.calculus import Result, real_number, symbolic
from aerostudy.mathematics.expressions import ExpressionError
from aerostudy.mathematics.numerical import numerical

ARITY = {
    "complex": 1,
    "roots": 2,
    "taylor": 4,
    "sum": 1,
    "geometric": 2,
    "simplify": 1,
    "trig": 1,
    "gradient": 2,
    "divergence": 2,
    "curl": 2,
    "dot": 2,
    "cross": 2,
    "rotate2": 2,
    "rotate3": 3,
    "cylindrical": 1,
    "spherical": 1,
    "fromCyl": 1,
    "fromSphere": 1,
    "minimum": 3,
    "maximum": 3,
    "lagrange": 3,
    "spline": 3,
}


def _integer(text: str, low: int, high: int) -> int:
    if not re.fullmatch(r"[0-9]{1,2}", text.strip()) or not low <= int(text) <= high:
        raise ExpressionError(message_key="tools.order")
    return int(text)


def _decimal(value: Any) -> str:
    return f"{real_number(value):.9g}"


def _complex(sp: Any, args: tuple[str, ...]) -> Result:
    z = sp.expand(symbolic(sp, args[0], "i"))
    if sp.count_ops(z) > 48:
        raise ExpressionError(message_key="calc.limit")
    n = _integer(args[1], 1, 12) if len(args) == 2 else None
    if z == 0:
        return Result("0", "0", 0.0)
    a, b = z.as_real_imag()
    radius = sp.sqrt(a * a + b * b)
    angle = sp.atan2(b, a)
    if n is None:
        r, theta = sp.latex(radius), sp.latex(angle)
        latex = (
            rf"\begin{{aligned}}z&={sp.latex(z)}"
            rf"\\&={r}\left(\cos({theta})+i\sin({theta})\right)"
            rf"\\&={r}\,e^{{i({theta})}}\end{{aligned}}"
        )
        return Result(
            f"{z} = {radius}*(cos({angle}) + i*sin({angle})) = {radius}*exp(i*({angle}))",
            latex,
            decimals=f"|z| ≈ {_decimal(radius)}   ·   arg(z) ≈ {_decimal(angle)} rad",
        )
    roots = [
        radius ** sp.Rational(1, n) * sp.exp(sp.I * (angle + 2 * k * sp.pi) / n) for k in range(n)
    ]
    lines = [rf"z_{{{k}}}&={sp.latex(item)}" for k, item in enumerate(roots)]
    return Result(
        "; ".join(map(str, roots)),
        r"\begin{aligned}" + r"\\".join(lines) + r"\end{aligned}",
        decimals="\n".join(f"z{k} ≈ {v.evalf(7)}" for k, v in enumerate(roots)),
    )


def _series(sp: Any, kind: str, args: tuple[str, ...]) -> Result:
    if kind == "sum":
        p = _integer(args[0], 2, 8)
        value = sp.zeta(p)
        return Result(
            str(value),
            rf"\sum_{{n=1}}^\infty \frac{{1}}{{n^{{{p}}}}}={sp.latex(value)}",
            real_number(value),
        )
    if kind == "geometric":
        a, q = (symbolic(sp, s) for s in args)
        if not q.is_Rational or abs(q) >= 1:
            raise ExpressionError(message_key="tools.diverges")
        value = a / (1 - q)
        return Result(
            str(value),
            rf"\sum_{{n=0}}^\infty \left({sp.latex(a)}\right)"
            rf"\left({sp.latex(q)}\right)^n={sp.latex(value)}",
            real_number(value),
        )
    x = sp.Symbol("x", real=True)
    order = _integer(args[2], 0, 8)
    center, at = (symbolic(sp, s) for s in (args[1], args[3]))
    f = symbolic(sp, args[0], "x", True)
    if sp.count_ops(f) > 18:
        raise ExpressionError(message_key="calc.limit")
    result = sp.S.Zero
    for k in range(order + 1):
        if sp.count_ops(f) > 150:
            raise ExpressionError(message_key="calc.limit")
        result += f.subs(x, center) * (x - center) ** k / sp.factorial(k)
        if k < order:
            f = f.diff(x)
    return Result(
        str(result), rf"T_{{{order}}}(x)={sp.latex(result)}", real_number(result.subs(x, at))
    )


def _trig(sp: Any, source: str) -> Result:
    """Distinct solutions on the half-open interval [0,2*pi)."""
    match = re.fullmatch(r"(sin|cos|tan)\s*\(\s*x\s*\)\s*=\s*(.+)", source.strip())
    if not match:
        raise ExpressionError(message_key="tools.equation")
    name = match[1]
    value = symbolic(sp, match[2])
    if not value.is_Rational:
        raise ExpressionError(message_key="tools.equation")
    if name != "tan" and abs(value) > 1:
        return Result("∅", r"\varnothing")
    if name == "sin":
        a = sp.asin(value)
        angles = [a, sp.pi - a]
    elif name == "cos":
        a = sp.acos(value)
        angles = [a, -a]
    else:
        a = sp.atan(value)
        angles = [a, a + sp.pi]
    roots = sorted({v + 2 * sp.pi if v < 0 else v for v in angles}, key=real_number)
    return Result(
        "; ".join(map(str, roots)),
        r"x\in\left\{" + ", ".join(map(sp.latex, roots)) + r"\right\}",
        decimals="; ".join(map(_decimal, roots)) + " rad",
    )


def _parts(text: str, n: int) -> list[str]:
    parts = text.split(";")
    if len(parts) != n or any(not s.strip() for s in parts):
        raise ExpressionError(message_key="tools.dimension")
    return parts


def _vector(sp: Any, text: str, n: int = 3) -> Any:
    return sp.Matrix([symbolic(sp, s) for s in _parts(text, n)])


def _report(sp: Any, values: list[Any], at: dict[Any, Any] | None = None) -> Result:
    exact = sp.Tuple(*values)
    numbers = [_decimal(v.subs(at or {})) for v in values]
    return Result(str(exact), sp.latex(exact), decimals="(" + "; ".join(numbers) + ")")


def _field(sp: Any, kind: str, source: str, point: str) -> Result:
    axes = sp.symbols("x y z", real=True)
    at = dict(zip(axes, _vector(sp, point), strict=True))
    if kind == "gradient":
        scalar = symbolic(sp, source, "xyz", True)
        return _report(sp, [scalar.diff(axis) for axis in axes], at)
    u, v, w = [symbolic(sp, s, "xyz", True) for s in _parts(source, 3)]
    x, y, z = axes
    if kind == "divergence":
        value = u.diff(x) + v.diff(y) + w.diff(z)
        return Result(str(value), sp.latex(value), real_number(value.subs(at)))
    return _report(sp, [w.diff(y) - v.diff(z), u.diff(z) - w.diff(x), v.diff(x) - u.diff(y)], at)


def _coordinates(sp: Any, kind: str, args: tuple[str, ...]) -> Result:
    vector = _vector(sp, args[0], 2 if kind == "rotate2" else 3)
    if kind in {"dot", "cross"}:
        other = _vector(sp, args[1])
        if kind == "dot":
            product = vector.dot(other)
            return Result(str(product), sp.latex(product), real_number(product))
        return _report(sp, list(vector.cross(other)))
    if kind in {"rotate2", "rotate3"}:
        theta = symbolic(sp, args[-1])
        c, s = sp.cos(theta), sp.sin(theta)
        if kind == "rotate2":
            x, y = vector
            return _report(sp, [x * c - y * s, x * s + y * c])
        axis = _vector(sp, args[1])
        if not axis.norm():
            raise ExpressionError(message_key="tools.axis")
        unit = axis / axis.norm()
        rotated = vector * c + unit.cross(vector) * s + unit * unit.dot(vector) * (1 - c)
        return _report(sp, list(rotated))
    if kind in {"cylindrical", "spherical"}:
        x, y, z = vector
        rho = sp.sqrt(x * x + y * y)
        if not rho:
            raise ExpressionError(message_key="tools.azimuth")
        azimuth = sp.atan2(y, x)
        if kind == "cylindrical":
            return _report(sp, [rho, azimuth, z])
        return _report(sp, [vector.norm(), azimuth, sp.atan2(rho, z)])
    radius, azimuth, third = vector
    if radius < 0 or (kind == "fromSphere" and not 0 <= third <= sp.pi):
        raise ExpressionError(message_key="tools.radius")
    rho, z = (
        (radius, third) if kind == "fromCyl" else (radius * sp.sin(third), radius * sp.cos(third))
    )
    return _report(sp, [rho * sp.cos(azimuth), rho * sp.sin(azimuth), z])


def compute(kind: str, *args: str) -> Result:
    if ARITY.get(kind) != len(args):
        raise ExpressionError(message_key="calc.unsupported")
    sp: Any = import_module("sympy")
    if kind in {"complex", "roots"}:
        return _complex(sp, args)
    if kind in {"sum", "geometric", "taylor"}:
        return _series(sp, kind, args)
    if kind == "simplify":
        expr = symbolic(sp, args[0], "x", True)
        if sp.count_ops(expr) > 18 or expr.has(sp.exp):
            raise ExpressionError(message_key="calc.limit")
        answer = sp.trigsimp(expr)
        return Result(
            str(answer), sp.latex(answer), None if answer.free_symbols else real_number(answer)
        )
    if kind == "trig":
        return _trig(sp, args[0])
    if kind in {"gradient", "divergence", "curl"}:
        return _field(sp, kind, *args)
    if kind in {"minimum", "maximum", "lagrange", "spline"}:
        return numerical(sp, kind, *args)
    return _coordinates(sp, kind, args)
