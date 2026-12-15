"""A whitelisted arithmetic evaluator for expressions stored in the ontology.

Answer expressions and mal-rules are *data* held in the OWL file.  They must
never be passed to Python's ``eval``: anyone able to edit the ontology could
then run arbitrary code on the server.  Instead each expression is parsed
into an abstract syntax tree and only a small, explicitly listed set of node
types, operators, functions and names is interpreted.
"""

from __future__ import annotations

import ast
import math
import operator
from typing import Mapping

MAX_EXPRESSION_CHARS = 200
MAX_EXPONENT = 6  # guards against expressions such as 9**9**9
MAX_NODES = 80

_BINARY = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_UNARY = {ast.USub: operator.neg, ast.UAdd: operator.pos}
FUNCTIONS = {
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "sqrt": math.sqrt,
    "abs": abs,
    "radians": math.radians,
    "degrees": math.degrees,
}
CONSTANTS = {"pi": math.pi}


class UnsafeExpressionError(ValueError):
    """The expression uses a construct that is not on the whitelist."""


class EvaluationError(ArithmeticError):
    """The expression is permitted but cannot be evaluated (e.g. division by zero)."""


def safe_eval(expression: str, variables: Mapping[str, float]) -> float:
    """Evaluate ``expression`` using only whitelisted arithmetic and ``variables``."""
    if not isinstance(expression, str) or not expression.strip():
        raise UnsafeExpressionError("empty expression")
    if len(expression) > MAX_EXPRESSION_CHARS:
        raise UnsafeExpressionError("expression too long")
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise UnsafeExpressionError(f"not a valid expression: {exc.msg}") from None
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise UnsafeExpressionError("expression too complex")
    try:
        value = _evaluate(tree.body, variables)
    except UnsafeExpressionError:
        raise  # a refusal must never be reported as an arithmetic problem
    except (ZeroDivisionError, OverflowError, ValueError) as exc:
        raise EvaluationError(str(exc)) from None
    if isinstance(value, complex) or not math.isfinite(value):
        raise EvaluationError("result is not a finite real number")
    return float(value)


def _evaluate(node: ast.AST, variables: Mapping[str, float]) -> float:
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise UnsafeExpressionError("only numeric constants are allowed")
        return node.value
    if isinstance(node, ast.Name):
        if node.id in variables:
            return variables[node.id]
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        raise UnsafeExpressionError(f"unknown name '{node.id}'")
    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY:
        left, right = _evaluate(node.left, variables), _evaluate(node.right, variables)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise UnsafeExpressionError("exponent too large")
        return _BINARY[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_evaluate(node.operand, variables))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS or node.keywords:
            raise UnsafeExpressionError("function not allowed")
        return FUNCTIONS[node.func.id](*[_evaluate(arg, variables) for arg in node.args])
    raise UnsafeExpressionError(f"{type(node).__name__} is not allowed")


def names_in(expression: str) -> set[str]:
    """Variable names referenced by an expression (used to validate the ontology content)."""
    tree = ast.parse(expression, mode="eval")
    called = {
        n.func.id
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} - called - set(CONSTANTS)
