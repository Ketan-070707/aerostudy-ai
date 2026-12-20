"""Small exact systems and matrices. Inputs are parsed by the arithmetic grammar."""

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

from aerostudy.mathematics.expressions import MAX_LENGTH, Expression, ExpressionError, exact, parse

MAX_SIZE = 6
type Rows = tuple[tuple[Fraction, ...], ...]
type Polynomial = dict[str, Fraction]  # sorted monomials, "" is the constant


@dataclass(frozen=True)
class Problem:
    rows: tuple[tuple[Expression, ...], ...]
    matrix: bool

    @property
    def first(self) -> Expression:
        return self.rows[0][0]

    @property
    def calculable(self) -> bool:
        return self.matrix or self.first.op == "=" or self.first.numeric

    def latex(self) -> str:
        if not self.matrix and len(self.rows) == 1:
            return self.first.latex()
        env = "bmatrix" if self.matrix else "gathered"
        body = r" \\ ".join(" & ".join(cell.latex() for cell in row) for row in self.rows)
        return rf"\begin{{{env}}}{body}\end{{{env}}}"


def problem(text: str) -> Problem:
    if len(text) > MAX_LENGTH:
        raise ExpressionError(message_key="math.limit")
    text = text.strip()
    matrix = text.startswith("[") and text.endswith("]")
    parts = (text[1:-1] if matrix else text).split(";")
    if len(parts) > MAX_SIZE:
        raise ExpressionError(message_key="math.size")
    rows = tuple(
        tuple(parse(c) for c in part.split()) if matrix else (parse(part),) for part in parts
    )
    width = len(rows[0])
    if not 1 <= width <= MAX_SIZE or any(len(row) != width for row in rows):
        raise ExpressionError(message_key="math.size")
    if matrix and not all(cell.numeric for row in rows for cell in row):
        raise ExpressionError(message_key="math.entries")
    if not matrix and len(parts) > 1 and any(row[0].op != "=" for row in rows):
        raise ExpressionError(message_key="math.equations")
    return Problem(rows, matrix)


@dataclass(frozen=True)
class Step:
    operation: str
    rows: Rows


@dataclass(frozen=True)
class Solution:
    kind: str
    variables: tuple[str, ...]
    values: tuple[str, ...]
    steps: tuple[Step, ...]
    free: tuple[str, ...] = ()


@dataclass(frozen=True)
class Eigenpair:
    value: str
    vector: tuple[str, ...]


@dataclass(frozen=True)
class MatrixReport:
    rank: int
    determinant: Fraction | None
    inverse: Rows | None
    spectrum: tuple[Eigenpair, ...]
    approximate: bool
    steps: tuple[Step, ...]


def _bounded(value: Fraction) -> Fraction:
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > 64:
        raise ExpressionError(message_key="math.limit")
    return value


def _product(a: Polynomial, b: Polynomial) -> Polynomial:
    result: Polynomial = {}
    for u, x in a.items():
        for v, y in b.items():
            term = "".join(sorted(u + v))
            if len(term) > 2:
                raise ExpressionError(message_key="math.equations")
            result[term] = _bounded(result.get(term, Fraction()) + x * y)
    return result


def _polynomial(expr: Expression, variables: set[str]) -> Polynomial:
    """Expand only degree-two products. Never cancel a variable denominator."""
    op = expr.op
    if expr.numeric:
        return {"": _bounded(Fraction(exact(expr)))}
    if not expr.args and len(op) == 1:
        variables.add(op)
        if len(variables) > MAX_SIZE:
            raise ExpressionError(message_key="math.size")
        return {op: Fraction(1)}
    if op not in {"+", "-", "=", "group", "*", "/", "^"}:
        raise ExpressionError(message_key="math.equations")
    left = _polynomial(expr.args[0], variables)
    if len(expr.args) == 1:
        return _product({"": Fraction(-1)}, left) if op == "-" else left
    right = _polynomial(expr.args[1], variables)
    if op == "*":
        return _product(left, right)
    if op in {"^", "/"}:
        if not expr.args[1].numeric:
            raise ExpressionError(message_key="math.equations")
        value = right[""]
        if op == "/":
            if not value:
                raise ExpressionError(message_key="math.zero")
            return _product(left, {"": 1 / value})
        if value == 2:
            return _product(left, left)
        if value == 1:
            return left
        raise ExpressionError(message_key="math.equations")
    for term, coef in right.items():
        left[term] = _bounded(left.get(term, Fraction()) + (coef if op == "+" else -coef))
    return left


def _reduce(rows: Rows, width: int) -> tuple[list[int], Fraction, tuple[Step, ...]]:
    """Gauss-Jordan on the first width columns. Keep immutable step snapshots."""
    data = list(rows)
    steps = [Step("", rows)]
    pivots: list[int] = []
    determinant = Fraction(1)
    for col in range(width):
        i = len(pivots)
        pivot = next((k for k in range(i, len(data)) if data[k][col]), None)
        if pivot is None:
            continue
        if pivot != i:
            data[i], data[pivot] = data[pivot], data[i]
            determinant = -determinant
            steps.append(Step(f"L{i + 1} ↔ L{pivot + 1}", tuple(data)))
        divisor = data[i][col]
        determinant *= divisor
        if divisor != 1:
            data[i] = tuple(x / divisor for x in data[i])
            steps.append(Step(f"L{i + 1} ← L{i + 1} / ({divisor})", tuple(data)))
        for k, row in enumerate(data):
            factor = row[col]
            if k == i or not factor:
                continue
            data[k] = tuple(x - factor * y for x, y in zip(row, data[i], strict=True))
            sign = "\u2212" if factor > 0 else "+"
            scale = "" if abs(factor) == 1 else f"({abs(factor)}) "
            steps.append(Step(f"L{k + 1} ← L{k + 1} {sign} {scale}L{i + 1}", tuple(data)))
        pivots.append(col)
    return pivots, determinant if len(pivots) == width else Fraction(), tuple(steps)


def _quadratic(poly: Polynomial, name: str) -> Solution:
    import sympy as sp  # pyright: ignore[reportMissingTypeStubs]

    a, b, c = (poly.get(term, Fraction()) for term in (name * 2, name, ""))
    delta = b * b - 4 * a * c
    root: Any = sp.sqrt(sp.Rational(delta.numerator, delta.denominator))  # pyright: ignore[reportUnknownMemberType]
    values = tuple(
        f"{name} = {(-b + sign * root) / (2 * a)}" for sign in ((-1, 1) if delta else (1,))
    )
    return Solution("roots", (name,), values, ())


def _system(p: Problem) -> Solution:
    variables: set[str] = set()
    polys = [_polynomial(row[0], variables) for row in p.rows]
    names = tuple(sorted(variables))
    if not names:
        raise ExpressionError(message_key="math.equations")
    if any(len(term) > 1 and value for poly in polys for term, value in poly.items()):
        if len(names) == len(polys) == 1:
            return _quadratic(polys[0], names[0])
        raise ExpressionError(message_key="math.equations")
    augmented = tuple(
        (*tuple(poly.get(x, Fraction()) for x in names), -poly.get("", Fraction()))
        for poly in polys
    )
    pivots, _, steps = _reduce(augmented, len(names))
    final = steps[-1].rows
    if any(not any(row[:-1]) and row[-1] for row in final):
        return Solution("none", names, (), steps)
    free = [j for j in range(len(names)) if j not in pivots]
    values: list[str] = []
    for i, col in enumerate(pivots):
        row = final[i]
        value = str(row[-1])
        for j in free:
            coeff = row[j]
            if coeff:
                sign = "\u2212" if coeff > 0 else "+"
                scale = "" if abs(coeff) == 1 else str(abs(coeff))
                value += f" {sign} {scale}{names[j]}"
        values.append(f"{names[col]} = {value}")
    return Solution(
        "infinite" if free else "unique", names, tuple(values), steps, tuple(names[j] for j in free)
    )


def _spectrum(rows: Rows) -> tuple[Eigenpair, ...]:
    if len(rows) <= 2:
        import sympy as sp  # pyright: ignore[reportMissingTypeStubs]

        matrix: Any = sp.Matrix(rows)
        return tuple(
            Eigenpair(str(value), tuple(map(str, vector)))
            for value, _, basis in matrix.eigenvects()
            for vector in basis
        )
    import numpy as np

    try:
        values, vectors = np.linalg.eig(np.asarray(rows, dtype=float))
    except np.linalg.LinAlgError as error:
        raise ExpressionError(message_key="math.spectrumError") from error
    return tuple(
        Eigenpair(f"{value:.8g}", tuple(f"{x:.8g}" for x in vector))
        for value, vector in zip(values, vectors.T, strict=True)
    )


def _matrix(p: Problem) -> MatrixReport:
    rows = tuple(tuple(_bounded(Fraction(exact(cell))) for cell in row) for row in p.rows)
    width = len(rows[0])
    square = width == len(rows)
    expanded = rows
    if square:
        expanded = tuple(
            row + tuple(Fraction(int(i == j)) for j in range(width)) for i, row in enumerate(rows)
        )
    pivots, det, steps = _reduce(expanded, width)
    inverse = None
    if square and det:
        inverse = tuple(row[width:] for row in steps[-1].rows)
    return MatrixReport(
        len(pivots),
        det if square else None,
        inverse,
        _spectrum(rows) if square else (),
        square and width > 2,
        steps,
    )


def solve(p: Problem) -> Solution | MatrixReport | str:
    if p.matrix:
        return _matrix(p)
    if p.first.op == "=":
        return _system(p)
    return exact(p.first)
