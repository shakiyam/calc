"""Safe AST-based expression evaluation with whitelisted operators and functions"""

import ast
import math
import operator as op
from collections.abc import Callable
from datetime import timedelta
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from typing import Any, Final, cast

from .time_utils import to_scalar

_ALLOWED_BINARY_OPERATORS: Final[dict[type, Callable[[Any, Any], Any]]] = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
}


def _validate_uniform_types(args: tuple[Decimal | timedelta, ...], function_name: str) -> type:
    """Validate that all arguments are of the same type"""
    if not args:
        raise TypeError(f"{function_name} expected at least 1 argument, got 0")

    expected_type = type(args[0])

    for arg in args:
        if not isinstance(arg, expected_type):
            raise TypeError(f"Cannot mix timedelta and Decimal in {function_name}")

    return expected_type


def _ensure_decimal(value: Decimal | timedelta) -> Decimal:
    """Ensure value is Decimal, raising TypeError for timedelta"""
    if isinstance(value, Decimal):
        return value
    else:
        raise TypeError(f"Math functions only accept Decimal values, got {type(value).__name__}")


def _to_float_args(
    args: list[Decimal | timedelta], kwargs: dict[str, Decimal | timedelta]
) -> tuple[list[float], dict[str, float]]:
    """Convert args and kwargs to floats, rejecting timedelta"""
    float_args = [float(_ensure_decimal(arg)) for arg in args]
    float_kwargs = {k: float(_ensure_decimal(v)) for k, v in kwargs.items()}
    return float_args, float_kwargs


def _apply_to_timedelta_seconds(td: timedelta, func: Callable[..., Any], *args: int) -> timedelta:
    """Apply function to timedelta by converting to seconds and back"""
    seconds = Decimal(str(td.total_seconds()))
    result_seconds = func(seconds, *args)
    return timedelta(seconds=float(result_seconds))


def _avg_wrapper(*args: Decimal | timedelta) -> Decimal | timedelta:
    """Calculate average of Decimal or timedelta values"""
    arg_type = _validate_uniform_types(args, "avg")

    if arg_type is timedelta:
        total_time = cast(timedelta, sum(args, timedelta()))
        avg_seconds = total_time.total_seconds() / len(args)
        return timedelta(seconds=avg_seconds)
    else:
        total = cast(Decimal, sum(args, Decimal("0")))
        return total / Decimal(len(args))


def _extremum(
    func: Callable[..., Any], name: str, args: tuple[Decimal | timedelta, ...]
) -> Decimal | timedelta:
    """Shared implementation for max/min"""
    if len(args) == 1:
        return args[0]
    _validate_uniform_types(args, name)
    return cast(Decimal | timedelta, func(*args))


def _max_wrapper(*args: Decimal | timedelta) -> Decimal | timedelta:
    """Return maximum of Decimal or timedelta values"""
    return _extremum(max, "max", args)


def _min_wrapper(*args: Decimal | timedelta) -> Decimal | timedelta:
    """Return minimum of Decimal or timedelta values"""
    return _extremum(min, "min", args)


def _sum_wrapper(*args: Decimal | timedelta) -> Decimal | timedelta:
    """Calculate sum of Decimal or timedelta values"""
    if not args:
        return Decimal("0")

    arg_type = _validate_uniform_types(args, "sum")

    if arg_type is timedelta:
        return sum(args, timedelta())
    else:
        return sum(args, Decimal("0"))


def _round_decimal(value: Decimal, precision: int, rounding: str) -> Decimal:
    """Round value to the given decimal places with the given rounding mode"""
    if precision:
        return value.quantize(Decimal(1).scaleb(-precision), rounding=rounding)
    return value.to_integral_value(rounding=rounding)


def _round_half_up(value: Decimal, precision: int = 0) -> Decimal:
    """Round with ties away from zero"""
    return _round_decimal(value, precision, ROUND_HALF_UP)


def _round_half_even(value: Decimal, precision: int = 0) -> Decimal:
    """Round with ties to even (banker's rounding)"""
    return _round_decimal(value, precision, ROUND_HALF_EVEN)


_MATH_FUNCTIONS: Final[dict[str, Callable[..., Any]]] = {
    "cos": math.cos,
    "exp": math.exp,
    "log": math.log,
    "sin": math.sin,
    "sqrt": math.sqrt,
    "tan": math.tan,
}

_ROUNDING_FUNCTIONS: Final[dict[str, Callable[..., Any]]] = {
    "ceil": math.ceil,
    "floor": math.floor,
    "round": _round_half_up,
    "roundeven": _round_half_even,
}

_AGGREGATE_FUNCTIONS: Final[dict[str, Callable[..., Any]]] = {
    "abs": abs,
    "avg": _avg_wrapper,
    "max": _max_wrapper,
    "min": _min_wrapper,
    "sum": _sum_wrapper,
}

_ALLOWED_FUNCTIONS: Final[dict[str, Callable[..., Any]]] = {
    **_MATH_FUNCTIONS,
    **_ROUNDING_FUNCTIONS,
    **_AGGREGATE_FUNCTIONS,
    "timedelta": timedelta,
}

_ALLOWED_CONSTANTS: Final[dict[str, Decimal]] = {
    "e": Decimal(str(math.e)),
    "pi": Decimal(str(math.pi)),
}

RESERVED_WORDS: Final[frozenset[str]] = frozenset(
    _ALLOWED_FUNCTIONS.keys() | _ALLOWED_CONSTANTS.keys()
)


def _can_mix_types(
    left: Decimal | timedelta, right: Decimal | timedelta, operator_type: type
) -> bool:
    """Check if type mixing is allowed for the given operation"""
    if isinstance(left, timedelta) and isinstance(right, Decimal):
        return operator_type in [ast.Mult, ast.Div]
    elif isinstance(left, Decimal) and isinstance(right, timedelta):
        return operator_type == ast.Mult
    else:
        return True


def _convert_for_mixed_operation(
    left: Decimal | timedelta, right: Decimal | timedelta
) -> tuple[Decimal | float | timedelta, Decimal | float | timedelta]:
    """Convert operands for mixed-type operations"""
    if isinstance(left, timedelta) and isinstance(right, Decimal):
        return left, float(right)
    elif isinstance(left, Decimal) and isinstance(right, timedelta):
        return float(left), right
    else:
        return left, right


def _eval_binop(
    left: Decimal | timedelta, right: Decimal | timedelta, operator_type: type
) -> Decimal | timedelta:
    """Evaluate binary operation with type mixing rules for timedelta and Decimal"""
    if operator_type not in _ALLOWED_BINARY_OPERATORS:
        raise TypeError(f"Unsupported operator: {operator_type.__name__}")

    if not _can_mix_types(left, right, operator_type):
        op_name = operator_type.__name__
        left_type = type(left).__name__
        right_type = type(right).__name__
        raise TypeError(f"Unsupported operation '{op_name}' between {left_type} and {right_type}")

    if operator_type in (ast.Div, ast.Mod) and not right:
        # Decimal raises InvalidOperation, not ZeroDivisionError, for 0 / 0 and x % 0
        raise ZeroDivisionError

    if operator_type is ast.Pow and isinstance(left, Decimal) and isinstance(right, Decimal):
        if not left and not right:
            # Decimal raises InvalidOperation for 0 ** 0, but int and float return 1
            return Decimal(1)
        if not left and right < 0:
            # Decimal returns Infinity instead of raising ZeroDivisionError
            raise ZeroDivisionError
        if left < 0 and right != right.to_integral_value():
            raise ValueError("A negative number to a fractional power has no real result")

    if operator_type is ast.Div and isinstance(left, timedelta) and isinstance(right, timedelta):
        # Native timedelta division returns a float, but ratios must be Decimal like other numbers
        return to_scalar(left, "sec") / to_scalar(right, "sec")

    operator_func = _ALLOWED_BINARY_OPERATORS[operator_type]
    converted_left, converted_right = _convert_for_mixed_operation(left, right)
    result = operator_func(converted_left, converted_right)
    return cast(Decimal | timedelta, result)


def _eval_math_func(
    func_name: str, args: list[Decimal | timedelta], kwargs: dict[str, Decimal | timedelta]
) -> Decimal:
    """Evaluate math functions"""
    float_args, float_kwargs = _to_float_args(args, kwargs)
    result = _MATH_FUNCTIONS[func_name](*float_args, **float_kwargs)
    return Decimal(str(result))


def _eval_rounding_func(func_name: str, args: list[Decimal | timedelta]) -> Decimal | timedelta:
    """Evaluate rounding functions"""
    if isinstance(args[0], timedelta):
        if func_name in ("round", "roundeven") and len(args) > 1:
            precision = int(_ensure_decimal(args[1]))
            return _apply_to_timedelta_seconds(args[0], _ROUNDING_FUNCTIONS[func_name], precision)
        else:
            return _apply_to_timedelta_seconds(args[0], _ROUNDING_FUNCTIONS[func_name])
    else:
        decimal_arg = _ensure_decimal(args[0])
        if func_name in ("round", "roundeven") and len(args) > 1:
            precision = int(_ensure_decimal(args[1]))
            return cast(Decimal, _ROUNDING_FUNCTIONS[func_name](decimal_arg, precision))
        else:
            result = _ROUNDING_FUNCTIONS[func_name](decimal_arg)
            return Decimal(str(result))


def _eval_timedelta(
    args: list[Decimal | timedelta], kwargs: dict[str, Decimal | timedelta]
) -> timedelta:
    """Evaluate timedelta function"""
    float_args, float_kwargs = _to_float_args(args, kwargs)
    return timedelta(*float_args, **float_kwargs)


def _eval_func(
    func_name: str, args: list[Decimal | timedelta], kwargs: dict[str, Decimal | timedelta]
) -> Decimal | timedelta:
    """Dispatch function call to appropriate handler"""
    if func_name not in _ALLOWED_FUNCTIONS:
        raise TypeError(f"Unsupported function: {func_name}")

    if func_name in _MATH_FUNCTIONS:
        return _eval_math_func(func_name, args, kwargs)
    elif func_name in _ROUNDING_FUNCTIONS:
        return _eval_rounding_func(func_name, args)
    elif func_name == "timedelta":
        return _eval_timedelta(args, kwargs)
    else:
        result = _ALLOWED_FUNCTIONS[func_name](*args, **kwargs)
        return cast(Decimal | timedelta, result)


def _eval_node(node: ast.AST, expression: str) -> Decimal | timedelta:
    """Recursively evaluate AST node to Decimal or timedelta"""
    if isinstance(node, ast.Constant):
        if not isinstance(node.value, (int, float)):
            raise TypeError(f"Unsupported constant type: {type(node.value).__name__}")
        original_str = expression[node.col_offset : node.end_col_offset]
        return Decimal(original_str)
    elif isinstance(node, ast.BinOp):
        left = _eval_node(node.left, expression)
        right = _eval_node(node.right, expression)
        return _eval_binop(left, right, type(node.op))
    elif isinstance(node, ast.UnaryOp):
        if isinstance(node.op, ast.UAdd):
            return _eval_node(node.operand, expression)
        elif isinstance(node.op, ast.USub):
            return -_eval_node(node.operand, expression)
        else:
            raise TypeError(f"Unsupported unary operator: {type(node.op).__name__}")
    elif isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise TypeError(f"Unsupported function call type: {type(node.func).__name__}")
        func_name = node.func.id
        args = [_eval_node(arg, expression) for arg in node.args]
        kwargs = {}
        for keyword in node.keywords:
            if keyword.arg is None:
                raise TypeError("Unsupported syntax: '**' argument unpacking")
            kwargs[keyword.arg] = _eval_node(keyword.value, expression)
        return _eval_func(func_name, args, kwargs)
    elif isinstance(node, ast.Name):
        if node.id in _ALLOWED_CONSTANTS:
            return _ALLOWED_CONSTANTS[node.id]
        raise TypeError(f"Unsupported name: {node.id}")
    elif isinstance(node, ast.Tuple):
        # A stray comma parses as a tuple, e.g. "1,20"
        raise ValueError(
            "Invalid comma: use ',' as a thousands separator like '1,000' "
            "or between function arguments like 'max(1, 2)'"
        )
    else:
        raise TypeError(f"Unsupported AST node type: {type(node).__name__}")


def safe_eval(expression: str) -> Decimal | timedelta:
    """Safely evaluate mathematical expression using AST-based whitelist approach"""
    node = ast.parse(expression, mode="eval").body
    return _eval_node(node, expression)
