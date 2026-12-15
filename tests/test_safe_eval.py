"""The expression evaluator must compute correctly and refuse anything that is not plain arithmetic."""

import math

import pytest

from jouletutor.safe_eval import EvaluationError, UnsafeExpressionError, names_in, safe_eval


@pytest.mark.parametrize(
    "expression, variables, expected",
    [
        ("F*s*cos(theta)", dict(F=60, s=4.0, theta=math.radians(25)), 217.5139),
        ("0.5*m*v**2", dict(m=1200, v=15), 135000.0),
        ("sqrt(2*g*h)", dict(g=9.81, h=5.0), 9.904544),
        ("-(a - b)/2 + abs(-3)", dict(a=10, b=4), 0.0),
        ("tau*2*pi*N/60", dict(tau=150, N=3000), 47123.8898),
        ("degrees(radians(30))", {}, 30.0),
    ],
)
def test_evaluates_arithmetic(expression, variables, expected):
    assert safe_eval(expression, variables) == pytest.approx(expected, rel=1e-6)


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('echo hacked')",  # code execution
        "open('/etc/passwd').read()",  # file access
        "m.__class__",  # attribute access
        "[x for x in (1, 2)]",  # comprehension
        "lambda: 1",  # lambda
        "m if m else 2",  # conditional
        "'a' * 3",  # string constant
        "exec('1')",
        "eval('1')",
        "pow(2, 3)",  # functions not on the whitelist
        "m[0]",  # subscript
        "unknown + 1",  # undefined name
        "9**9**9",  # resource exhaustion
        "True + 1",  # boolean constant
        "cos(theta=1)",  # keyword argument
        "",  # empty
        "1 +",  # syntax error
        "1" + "+1" * 150,  # too long
    ],
)
def test_rejects_unsafe_expressions(expression):
    with pytest.raises(UnsafeExpressionError):
        safe_eval(expression, {"m": 2.0, "theta": 1.0})


@pytest.mark.parametrize("expression", ["1/0", "sqrt(-4)", "x/(y - y)"])
def test_reports_arithmetic_errors(expression):
    with pytest.raises(EvaluationError):
        safe_eval(expression, {"x": 1.0, "y": 2.0})


def test_names_in_ignores_functions_and_constants():
    assert names_in("m*g*sin(theta) + raw_v*pi") == {"m", "g", "theta", "raw_v"}
