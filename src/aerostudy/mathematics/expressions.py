"""Bounded arithmetic grammar. Never pass input text to Python or a CAS parser."""

import re
from dataclasses import dataclass
from typing import Any

from aerostudy.core.errors import AeroStudyError

_TOKEN = re.compile(r"[0-9]+(?:[.,][0-9]+)?|[a-zA-Z]+|[()+*/^=-]|\S")
_FUNCTIONS = {"sin", "cos", "tan", "ln", "exp", "sqrt"}
_PRECEDENCE = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 4}
_TRANSLATE = str.maketrans(
    {"π": " pi ", "\u00d7": "*", "·": "*", "÷": "/", "\u2212": "-", "²": "^2 ", "³": "^3 "}
)
MAX_LENGTH = 512
MAX_BITS = 2048


class ExpressionError(AeroStudyError):
    default_message_key = "math.syntax"


def _limit() -> ExpressionError:
    return ExpressionError("Expression too large", message_key="math.limit")


@dataclass(frozen=True, slots=True)
class Expression:
    op: str
    args: tuple["Expression", ...] = ()

    @property
    def numeric(self) -> bool:
        if not self.args:
            return self.op[0].isdigit()
        return self.op not in _FUNCTIONS | {"="} and all(a.numeric for a in self.args)

    def latex(self) -> str:
        """Preserve grouping and operand order, including before simplification."""
        op = self.op
        if not self.args:
            return r"\pi" if op == "pi" else op
        left = self.args[0].latex()
        if op == "sqrt":
            return rf"\sqrt{{{left}}}"
        if op in _FUNCTIONS or op == "group":
            name = "" if op == "group" else "\\" + op
            return rf"{name}\left({left}\right)"
        if len(self.args) == 1:
            return op + left
        right = self.args[1].latex()
        if op == "/":
            return rf"\frac{{{left}}}{{{right}}}"
        if op == "^":
            return f"{left}^{{{right}}}"
        symbol = r"\cdot" if op == "*" else op
        return f"{left} {symbol} {right}"


def _tokens(text: str) -> list[str]:
    if len(text) > MAX_LENGTH:
        raise _limit()
    result: list[str] = []
    for token in _TOKEN.findall(text.translate(_TRANSLATE)):
        if token[0] in "0123456789":
            if len(token) > 64:
                raise _limit()
            result.append(token.replace(",", "."))
        elif token in _FUNCTIONS or token in {"pi", "(", ")", "="} or token in _PRECEDENCE:
            result.append(token)
        elif re.fullmatch("[a-zA-Z]", token) or re.fullmatch("[xyzabctuv]{2,3}", token):
            result.extend(token)
        else:
            raise ExpressionError("Unsupported token")
    if len(result) > 128:
        raise _limit()
    return [*result, ""]


class _Parser:
    def __init__(self, text: str) -> None:
        self.tokens = _tokens(text)
        self.index = 0

    @property
    def current(self) -> str:
        return self.tokens[self.index]

    def take(self) -> str:
        token = self.current
        if not token:
            raise ExpressionError("Missing operand")
        self.index += 1
        return token

    def expression(self, minimum: int = 1, depth: int = 0) -> Expression:
        if depth > 32:
            raise _limit()
        token = self.take()
        if token in {"+", "-"}:
            left = Expression(token, (self.expression(3, depth + 1),))
        elif token == "(" or token in _FUNCTIONS:
            if token != "(" and self.take() != "(":
                raise ExpressionError("Expected opening parenthesis")
            inner = self.expression(1, depth + 1)
            if self.take() != ")":
                raise ExpressionError("Expected closing parenthesis")
            left = Expression("group" if token == "(" else token, (inner,))
        elif token[0].isalnum():
            left = Expression(token)
        else:
            raise ExpressionError("Missing operand")
        while self.current:
            implicit = self.current == "(" or self.current.isalpha()
            op = "*" if implicit else self.current
            rank = _PRECEDENCE.get(op, 0)
            if rank < minimum:
                break
            if not implicit:
                self.take()
            right = self.expression(rank if op == "^" else rank + 1, depth + 1)
            left = Expression(op, (left, right))
        return left


def parse(text: str) -> Expression:
    """Parse arithmetic or a single equality. Products and division associate left."""
    parser = _Parser(text)
    result = parser.expression()
    if parser.current == "=":
        parser.take()
        result = Expression("=", (result, parser.expression()))
    if parser.current:
        raise ExpressionError("Unexpected trailing tokens")
    return result


def exact(expr: Expression) -> str:
    """Exact rational arithmetic only. Bound powers before constructing large integers."""
    if not expr.numeric:
        raise ExpressionError("Preview only", message_key="math.domain")
    from sympy import Rational  # pyright: ignore[reportMissingTypeStubs]

    def evaluate(node: Expression) -> Any:
        if not node.args:
            return Rational(node.op)
        left = evaluate(node.args[0])
        if len(node.args) == 1:
            return -left if node.op == "-" else left
        right = evaluate(node.args[1])
        match node.op:
            case "+":
                result = left + right
            case "-":
                result = left - right
            case "*":
                result = left * right
            case "/":
                if not right:
                    raise ExpressionError("Division by zero", message_key="math.zero")
                result = left / right
            case "^":
                if right.q != 1 or (not left and right <= 0):
                    raise ExpressionError(
                        "Undefined or noninteger power", message_key="math.domain"
                    )
                bits = max(int(left.p).bit_length(), int(left.q).bit_length())
                if bits * abs(int(right)) > MAX_BITS:
                    raise _limit()
                result = left**right
            case _:
                raise ExpressionError("Unsupported operator")
        if max(int(result.p).bit_length(), int(result.q).bit_length()) > MAX_BITS:
            raise _limit()
        return result

    return str(evaluate(expr))
