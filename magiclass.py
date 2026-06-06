from __future__ import annotations

import atexit
import ast
import io
import inspect
import linecache
import pickle
import pprint
import re
import reprlib
import subprocess
import sys
import threading
import textwrap
import tokenize
import types
import weakref
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol, runtime_checkable


SignatureKey = tuple[str, tuple[str, ...], tuple[tuple[str, str], ...]]
_THIS_FILE = Path(__file__).resolve()
_CLASS_PLACEHOLDER = object()
_NO_FALLBACK = object()


_SAFE_REPR = reprlib.Repr()
_SAFE_REPR.maxstring = 120
_SAFE_REPR.maxother = 120


MAGIC_METHOD_HINTS: dict[str, str] = {
    "__add__": "Return the combined value for self + other.",
    "__sub__": "Return the difference for self - other.",
    "__mul__": "Return the product for self * other.",
    "__matmul__": "Return the matrix-style combination for self @ other.",
    "__truediv__": "Return the true-division result for self / other.",
    "__floordiv__": "Return the floor-division result for self // other.",
    "__mod__": "Return the modulo result for self % other.",
    "__divmod__": "Return the two-value tuple required by divmod(self, other).",
    "__pow__": "Return the exponentiation result for pow(self, other[, mod]).",
    "__lshift__": "Return the left-shift result for self << other.",
    "__rshift__": "Return the right-shift result for self >> other.",
    "__and__": "Return the bitwise-and result for self & other.",
    "__xor__": "Return the bitwise-xor result for self ^ other.",
    "__or__": "Return the bitwise-or result for self | other.",
    "__radd__": "Return the reflected result for other + self.",
    "__rsub__": "Return the reflected result for other - self.",
    "__rmul__": "Return the reflected result for other * self.",
    "__rmatmul__": "Return the reflected result for other @ self.",
    "__rtruediv__": "Return the reflected result for other / self.",
    "__rfloordiv__": "Return the reflected result for other // self.",
    "__rmod__": "Return the reflected result for other % self.",
    "__rdivmod__": "Return the reflected two-value tuple for divmod(other, self).",
    "__rpow__": "Return the reflected result for pow(other, self[, mod]).",
    "__rlshift__": "Return the reflected result for other << self.",
    "__rrshift__": "Return the reflected result for other >> self.",
    "__rand__": "Return the reflected result for other & self.",
    "__rxor__": "Return the reflected result for other ^ self.",
    "__ror__": "Return the reflected result for other | self.",
    "__iadd__": "Mutate self when sensible and return self or the updated value.",
    "__isub__": "Mutate self when sensible and return self or the updated value.",
    "__imul__": "Mutate self when sensible and return self or the updated value.",
    "__imatmul__": "Mutate self when sensible and return self or the updated value.",
    "__itruediv__": "Mutate self when sensible and return self or the updated value.",
    "__ifloordiv__": "Mutate self when sensible and return self or the updated value.",
    "__imod__": "Mutate self when sensible and return self or the updated value.",
    "__ipow__": "Mutate self when sensible and return self or the updated value.",
    "__ilshift__": "Mutate self when sensible and return self or the updated value.",
    "__irshift__": "Mutate self when sensible and return self or the updated value.",
    "__iand__": "Mutate self when sensible and return self or the updated value.",
    "__ixor__": "Mutate self when sensible and return self or the updated value.",
    "__ior__": "Mutate self when sensible and return self or the updated value.",
    "__lt__": "Return a bool for self < other.",
    "__le__": "Return a bool for self <= other.",
    "__eq__": "Return a bool for self == other.",
    "__ne__": "Return a bool for self != other.",
    "__gt__": "Return a bool for self > other.",
    "__ge__": "Return a bool for self >= other.",
    "__bool__": "Return a bool.",
    "__hash__": "Return an int hash.",
    "__len__": "Return a non-negative int.",
    "__length_hint__": "Return an int length hint.",
    "__getitem__": "Return the indexed value or raise KeyError/IndexError when appropriate.",
    "__setitem__": "Store the provided value and return None.",
    "__delitem__": "Delete the indexed value and return None.",
    "__contains__": "Return a bool.",
    "__iter__": "Return an iterator.",
    "__next__": "Return the next item or raise StopIteration.",
    "__reversed__": "Return an iterator in reverse order.",
    "__call__": "Treat args and kwargs as a direct call payload and return the result.",
    "__enter__": "Return the context value for a with-statement.",
    "__exit__": "Return a bool indicating whether to suppress the exception.",
    "__str__": "Return a human-readable string.",
    "__bytes__": "Return bytes.",
    "__format__": "Return a formatted string.",
    "__int__": "Return an int.",
    "__float__": "Return a float.",
    "__complex__": "Return a complex value.",
    "__index__": "Return an int usable as an index.",
    "__round__": "Return the rounded value expected by round().",
    "__trunc__": "Return the truncation result expected by math.trunc().",
    "__floor__": "Return the floor result expected by math.floor().",
    "__ceil__": "Return the ceil result expected by math.ceil().",
    "__neg__": "Return the unary negation result.",
    "__pos__": "Return the unary positive result.",
    "__abs__": "Return the absolute value.",
    "__invert__": "Return the bitwise inversion result.",
    "__fspath__": "Return a str or bytes filesystem path.",
    "__await__": "Return an iterator suitable for await.",
    "__aiter__": "Return an async iterator object.",
    "__anext__": "Return the next async item or raise StopAsyncIteration.",
    "__aenter__": "Return the async context value.",
    "__aexit__": "Return a bool indicating whether to suppress the exception.",
}


SYNC_MAGIC_METHODS = (
    "__add__",
    "__sub__",
    "__mul__",
    "__matmul__",
    "__truediv__",
    "__floordiv__",
    "__mod__",
    "__divmod__",
    "__pow__",
    "__lshift__",
    "__rshift__",
    "__and__",
    "__xor__",
    "__or__",
    "__radd__",
    "__rsub__",
    "__rmul__",
    "__rmatmul__",
    "__rtruediv__",
    "__rfloordiv__",
    "__rmod__",
    "__rdivmod__",
    "__rpow__",
    "__rlshift__",
    "__rrshift__",
    "__rand__",
    "__rxor__",
    "__ror__",
    "__iadd__",
    "__isub__",
    "__imul__",
    "__imatmul__",
    "__itruediv__",
    "__ifloordiv__",
    "__imod__",
    "__ipow__",
    "__ilshift__",
    "__irshift__",
    "__iand__",
    "__ixor__",
    "__ior__",
    "__lt__",
    "__le__",
    "__eq__",
    "__ne__",
    "__gt__",
    "__ge__",
    "__bool__",
    "__hash__",
    "__len__",
    "__length_hint__",
    "__getitem__",
    "__setitem__",
    "__delitem__",
    "__contains__",
    "__iter__",
    "__next__",
    "__reversed__",
    "__call__",
    "__enter__",
    "__exit__",
    "__str__",
    "__bytes__",
    "__format__",
    "__int__",
    "__float__",
    "__complex__",
    "__index__",
    "__round__",
    "__trunc__",
    "__floor__",
    "__ceil__",
    "__neg__",
    "__pos__",
    "__abs__",
    "__invert__",
    "__fspath__",
    "__await__",
    "__aiter__",
)

ASYNC_MAGIC_METHODS = ("__aenter__", "__aexit__", "__anext__")
_DEFAULT_INSTANCE: "Magiclass | None" = None
_DEFAULT_INSTANCE_LOCK = threading.RLock()


BINOP_MAGIC_METHODS: dict[type[ast.operator], str] = {
    ast.Add: "__add__",
    ast.Sub: "__sub__",
    ast.Mult: "__mul__",
    ast.MatMult: "__matmul__",
    ast.Div: "__truediv__",
    ast.FloorDiv: "__floordiv__",
    ast.Mod: "__mod__",
    ast.Pow: "__pow__",
    ast.LShift: "__lshift__",
    ast.RShift: "__rshift__",
    ast.BitAnd: "__and__",
    ast.BitXor: "__xor__",
    ast.BitOr: "__or__",
}

REFLECTED_BINOP_MAGIC_METHODS: dict[type[ast.operator], str] = {
    ast.Add: "__radd__",
    ast.Sub: "__rsub__",
    ast.Mult: "__rmul__",
    ast.MatMult: "__rmatmul__",
    ast.Div: "__rtruediv__",
    ast.FloorDiv: "__rfloordiv__",
    ast.Mod: "__rmod__",
    ast.Pow: "__rpow__",
    ast.LShift: "__rlshift__",
    ast.RShift: "__rrshift__",
    ast.BitAnd: "__rand__",
    ast.BitXor: "__rxor__",
    ast.BitOr: "__ror__",
}

INPLACE_BINOP_MAGIC_METHODS: dict[type[ast.operator], str] = {
    ast.Add: "__iadd__",
    ast.Sub: "__isub__",
    ast.Mult: "__imul__",
    ast.MatMult: "__imatmul__",
    ast.Div: "__itruediv__",
    ast.FloorDiv: "__ifloordiv__",
    ast.Mod: "__imod__",
    ast.Pow: "__ipow__",
    ast.LShift: "__ilshift__",
    ast.RShift: "__irshift__",
    ast.BitAnd: "__iand__",
    ast.BitXor: "__ixor__",
    ast.BitOr: "__ior__",
}

UNARY_MAGIC_METHODS: dict[type[ast.unaryop], str] = {
    ast.USub: "__neg__",
    ast.UAdd: "__pos__",
    ast.Invert: "__invert__",
}

COMPARE_MAGIC_METHODS: dict[type[ast.cmpop], str] = {
    ast.Lt: "__lt__",
    ast.LtE: "__le__",
    ast.Eq: "__eq__",
    ast.NotEq: "__ne__",
    ast.Gt: "__gt__",
    ast.GtE: "__ge__",
}

BUILTIN_MAGIC_METHODS: dict[str, str] = {
    "abs": "__abs__",
    "bool": "__bool__",
    "bytes": "__bytes__",
    "complex": "__complex__",
    "divmod": "__divmod__",
    "float": "__float__",
    "format": "__format__",
    "hash": "__hash__",
    "int": "__int__",
    "iter": "__iter__",
    "len": "__len__",
    "next": "__next__",
    "reversed": "__reversed__",
    "round": "__round__",
    "str": "__str__",
}


def _qualified_type_name(value: Any) -> str:
    cls = type(value)
    return f"{cls.__module__}.{cls.__qualname__}"


def _safe_repr(value: Any) -> str:
    try:
        return _SAFE_REPR.repr(value)
    except Exception:
        return f"<unrepresentable {type(value).__name__}>"


def _find_external_frame() -> Any:
    frame = inspect.currentframe()
    if frame is not None:
        frame = frame.f_back

    while frame is not None:
        try:
            frame_path = Path(frame.f_code.co_filename).resolve()
        except Exception:
            frame_path = None
        if frame_path != _THIS_FILE:
            return frame
        frame = frame.f_back
    return None


@dataclass(frozen=True)
class CallSiteInsight:
    positional_names: tuple[str, ...]
    receiver_expression: str | None = None
    expression_source: str | None = None
    statement_source: str | None = None
    comment_hints: tuple[str, ...] = ()


@dataclass(frozen=True)
class _CallSiteMatch:
    positional_names: tuple[str, ...]
    receiver_expression: str | None
    expression_source: str | None
    start_line: int
    end_line: int


def _fallback_argument_names(positional_count: int) -> tuple[str, ...]:
    return tuple(f"arg{index}" for index in range(positional_count))


def _node_covers_line(node: ast.AST, line_number: int) -> bool:
    start_line = getattr(node, "lineno", None)
    end_line = getattr(node, "end_lineno", None)
    if start_line is None or end_line is None:
        return False
    return start_line <= line_number <= end_line


def _node_size_key(node: ast.AST) -> tuple[int, int, int]:
    start_line = getattr(node, "lineno", 0)
    end_line = getattr(node, "end_lineno", start_line)
    start_col = getattr(node, "col_offset", 0)
    end_col = getattr(node, "end_col_offset", start_col)
    line_span = end_line - start_line
    column_span = end_col - start_col if line_span == 0 else end_col
    return (line_span, column_span, start_col)


def _source_for_node(source_text: str, node: ast.AST | None) -> str | None:
    if node is None:
        return None
    segment = ast.get_source_segment(source_text, node)
    if segment is None:
        return None
    return textwrap.dedent(segment).strip() or None


def _argument_names_from_nodes(
    source_text: str,
    nodes: list[ast.AST],
    positional_count: int,
) -> tuple[str, ...]:
    names = []
    for index, node in enumerate(nodes):
        name = _source_for_node(source_text, node)
        names.append(name or f"arg{index}")

    while len(names) < positional_count:
        names.append(f"arg{len(names)}")

    return tuple(names[:positional_count])


def _match_call_node(
    method_name: str,
    node: ast.Call,
    source_text: str,
    positional_count: int,
) -> _CallSiteMatch | None:
    receiver_node: ast.AST | None = None
    argument_nodes: list[ast.AST] = []

    builtin_name = None
    if isinstance(node.func, ast.Name):
        builtin_name = BUILTIN_MAGIC_METHODS.get(node.func.id)
    elif isinstance(node.func, ast.Attribute) and node.func.attr == "fspath":
        builtin_name = "__fspath__"

    if builtin_name == method_name and node.args:
        receiver_node = node.args[0]
        if method_name == "__divmod__":
            argument_nodes = list(node.args[1:2])
        elif method_name in {"__format__", "__round__"}:
            argument_nodes = list(node.args[1:])
        else:
            argument_nodes = []
    elif builtin_name is None and method_name == "__call__":
        receiver_node = node.func
        argument_nodes = list(node.args)
    elif isinstance(node.func, ast.Attribute) and node.func.attr == method_name:
        receiver_node = node.func.value
        argument_nodes = list(node.args)
    else:
        return None

    return _CallSiteMatch(
        positional_names=_argument_names_from_nodes(source_text, argument_nodes, positional_count),
        receiver_expression=_source_for_node(source_text, receiver_node),
        expression_source=_source_for_node(source_text, node),
        start_line=node.lineno,
        end_line=node.end_lineno,
    )


def _match_operator_node(
    method_name: str,
    node: ast.AST,
    source_text: str,
    positional_count: int,
) -> _CallSiteMatch | None:
    receiver_node: ast.AST | None = None
    argument_nodes: list[ast.AST] = []

    if isinstance(node, ast.BinOp):
        direct_name = BINOP_MAGIC_METHODS.get(type(node.op))
        reflected_name = REFLECTED_BINOP_MAGIC_METHODS.get(type(node.op))
        if direct_name == method_name:
            receiver_node = node.left
            argument_nodes = [node.right]
        elif reflected_name == method_name:
            receiver_node = node.right
            argument_nodes = [node.left]
        else:
            return None
    elif isinstance(node, ast.AugAssign):
        if INPLACE_BINOP_MAGIC_METHODS.get(type(node.op)) != method_name:
            return None
        receiver_node = node.target
        argument_nodes = [node.value]
    elif isinstance(node, ast.UnaryOp):
        if UNARY_MAGIC_METHODS.get(type(node.op)) != method_name:
            return None
        receiver_node = node.operand
    elif isinstance(node, ast.Compare):
        if len(node.ops) != 1 or len(node.comparators) != 1:
            return None
        op = node.ops[0]
        comparator = node.comparators[0]
        if COMPARE_MAGIC_METHODS.get(type(op)) == method_name:
            receiver_node = node.left
            argument_nodes = [comparator]
        elif isinstance(op, (ast.In, ast.NotIn)) and method_name == "__contains__":
            receiver_node = comparator
            argument_nodes = [node.left]
        else:
            return None
    elif isinstance(node, ast.Subscript):
        if method_name != "__getitem__" or not isinstance(node.ctx, ast.Load):
            return None
        receiver_node = node.value
        argument_nodes = [node.slice]
    elif isinstance(node, ast.Assign):
        if method_name != "__setitem__" or len(node.targets) != 1:
            return None
        target = node.targets[0]
        if not isinstance(target, ast.Subscript):
            return None
        receiver_node = target.value
        argument_nodes = [target.slice, node.value]
    elif isinstance(node, ast.Delete):
        if method_name != "__delitem__" or len(node.targets) != 1:
            return None
        target = node.targets[0]
        if not isinstance(target, ast.Subscript):
            return None
        receiver_node = target.value
        argument_nodes = [target.slice]
    elif isinstance(node, ast.For):
        if method_name != "__iter__":
            return None
        receiver_node = node.iter
    elif isinstance(node, ast.AsyncFor):
        if method_name != "__aiter__":
            return None
        receiver_node = node.iter
    elif isinstance(node, ast.With):
        if method_name != "__enter__" or len(node.items) != 1:
            return None
        receiver_node = node.items[0].context_expr
    elif isinstance(node, ast.AsyncWith):
        if method_name != "__aenter__" or len(node.items) != 1:
            return None
        receiver_node = node.items[0].context_expr
    elif isinstance(node, ast.Await):
        if method_name != "__await__":
            return None
        receiver_node = node.value
    else:
        return None

    return _CallSiteMatch(
        positional_names=_argument_names_from_nodes(source_text, argument_nodes, positional_count),
        receiver_expression=_source_for_node(source_text, receiver_node),
        expression_source=_source_for_node(source_text, node),
        start_line=node.lineno,
        end_line=node.end_lineno,
    )


def _extract_inline_comment(line: str, minimum_column: int = 0) -> str | None:
    try:
        tokens = tokenize.generate_tokens(io.StringIO(line).readline)
    except tokenize.TokenError:
        return None

    for token_type, token_text, start, _, _ in tokens:
        if token_type == tokenize.COMMENT and start[1] >= minimum_column:
            return token_text.lstrip("#").strip() or None
    return None


def _extract_leading_comment_hints(lines: list[str], start_line: int) -> tuple[str, ...]:
    comments: list[str] = []
    index = start_line - 2
    while index >= 0:
        stripped = lines[index].strip()
        if not stripped:
            break
        if not stripped.startswith("#"):
            break
        text = stripped[1:].strip()
        if text:
            comments.append(text)
        index -= 1
    comments.reverse()
    return tuple(comments)


def _statement_source_from_lines(
    lines: list[str],
    start_line: int,
    end_line: int,
) -> str | None:
    if not lines or start_line <= 0 or end_line < start_line:
        return None
    segment = "".join(lines[start_line - 1 : end_line])
    normalized = textwrap.dedent(segment).strip()
    return normalized or None


def _find_smallest_enclosing_statement(tree: ast.AST, line_number: int) -> ast.stmt | None:
    candidates = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.stmt) and _node_covers_line(node, line_number)
    ]
    if not candidates:
        return None
    return min(candidates, key=_node_size_key)


def _infer_call_site_insight(method_name: str, positional_count: int) -> CallSiteInsight:
    fallback = _fallback_argument_names(positional_count)

    caller_frame = _find_external_frame()
    if caller_frame is None:
        return CallSiteInsight(positional_names=fallback)

    source_lines = linecache.getlines(caller_frame.f_code.co_filename, caller_frame.f_globals)
    if not source_lines:
        return CallSiteInsight(positional_names=fallback)

    source = "".join(source_lines)
    try:
        tree = ast.parse(source, mode="exec")
    except Exception:
        return CallSiteInsight(positional_names=fallback)

    line_number = caller_frame.f_lineno
    best_match: _CallSiteMatch | None = None
    best_match_key: tuple[int, int, int] | None = None

    for node in ast.walk(tree):
        if not _node_covers_line(node, line_number):
            continue
        if isinstance(node, ast.Call):
            match = _match_call_node(method_name, node, source, positional_count)
        else:
            match = _match_operator_node(method_name, node, source, positional_count)
        if match is None:
            continue
        node_key = _node_size_key(node)
        if best_match is None or best_match_key is None or node_key < best_match_key:
            best_match = match
            best_match_key = node_key

    statement = _find_smallest_enclosing_statement(tree, line_number)
    statement_start_line = (
        getattr(statement, "lineno", line_number)
        if statement is not None
        else getattr(best_match, "start_line", line_number)
    )
    statement_source = _statement_source_from_lines(source_lines, statement_start_line, line_number)
    comment_hints = list(_extract_leading_comment_hints(source_lines, statement_start_line))

    if best_match is None:
        if 0 < line_number <= len(source_lines):
            inline_comment = _extract_inline_comment(source_lines[line_number - 1])
            if inline_comment:
                comment_hints.append(inline_comment)
        return CallSiteInsight(
            positional_names=fallback,
            statement_source=statement_source,
            comment_hints=tuple(comment_hints),
        )

    comment_line = best_match.end_line
    if 0 < comment_line <= len(source_lines):
        inline_comment = _extract_inline_comment(source_lines[comment_line - 1])
        if inline_comment:
            comment_hints.append(inline_comment)

    return CallSiteInsight(
        positional_names=best_match.positional_names,
        receiver_expression=best_match.receiver_expression,
        expression_source=best_match.expression_source,
        statement_source=statement_source,
        comment_hints=tuple(comment_hints),
    )


def _signature_key_from_values(
    name: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> SignatureKey:
    positional_types = tuple(_qualified_type_name(value) for value in args)
    keyword_types = tuple(
        sorted((key, _qualified_type_name(value)) for key, value in kwargs.items())
    )
    return (name, positional_types, keyword_types)


def _normalize_generated_source(name: str, source: str) -> str:
    cleaned = source.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:python)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        cleaned = cleaned.strip()

    if cleaned.startswith(f"def {name}(") or cleaned.startswith(f"async def {name}("):
        return cleaned

    body = cleaned.splitlines() or ["pass"]
    indented = "\n".join(f"    {line}" if line else "" for line in body)
    return f"def {name}(self, *args, **kwargs):\n{indented}"


def _validate_generated_source(name: str, source: str) -> None:
    module = ast.parse(source, mode="exec")
    if len(module.body) != 1 or not isinstance(
        module.body[0], (ast.FunctionDef, ast.AsyncFunctionDef)
    ):
        raise ValueError(f"Generated source must define exactly one function for {name}")

    function_node = module.body[0]
    if function_node.name != name:
        raise ValueError(f"Generated source defined {function_node.name} instead of {name}")

    for node in ast.walk(function_node):
        if node is function_node:
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            raise ValueError(
                f"Generated method {name} must not define nested classes or functions"
            )


def _compile_generated_function(name: str, source: str) -> Callable[..., Any]:
    _validate_generated_source(name, source)
    namespace: dict[str, Any] = {}
    exec(source, namespace, namespace)
    function = namespace.get(name)
    if function is None or not callable(function):
        raise ValueError(f"Generated source did not define callable {name}")
    return function


def _infer_caller_script_path() -> Path | None:
    caller_frame = _find_external_frame()
    if caller_frame is None:
        return None
    try:
        return Path(caller_frame.f_code.co_filename).resolve()
    except Exception:
        return None


def _is_pathlike_class_name(name: str) -> bool:
    return name.lower().endswith("path")


def _ensure_state_dict(instance: Any) -> dict[str, Any]:
    state = getattr(instance, "state", None)
    if not isinstance(state, dict):
        state = {}
        setattr(instance, "state", state)
    return state


def _set_pathlike_state(instance: Any, value: str) -> None:
    state = _ensure_state_dict(instance)
    state["_path_value"] = value
    state["parts"] = [part for part in value.split("/") if part]
    state["is_absolute"] = value.startswith("/")


def _get_pathlike_value(instance: Any) -> str | None:
    state = getattr(instance, "state", None)
    if not isinstance(state, dict):
        return None
    raw_value = state.get("_path_value")
    if isinstance(raw_value, str):
        return raw_value
    parts = state.get("parts")
    if isinstance(parts, list):
        prefix = "/" if state.get("is_absolute") else ""
        return prefix + "/".join(str(part) for part in parts)
    return None


def _join_pathlike_value(base: str, segment: str) -> str:
    if not base:
        return segment
    if base.endswith("/"):
        return base.rstrip("/") + "/" + segment.lstrip("/")
    return base + "/" + segment.lstrip("/")


def _coerce_generated_class_result(
    instance: Any,
    class_name: str,
    method_name: str,
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    result: Any,
) -> Any:
    if not _is_pathlike_class_name(class_name):
        return result

    if method_name == "__init__":
        raw = args[0] if args else kwargs.get("path") or kwargs.get("value")
        if raw is not None and _get_pathlike_value(instance) is None:
            _set_pathlike_state(instance, str(raw))
        if result is _NO_FALLBACK:
            return None
        return result

    if method_name == "__truediv__":
        if isinstance(result, type(instance)):
            if _get_pathlike_value(result) is None:
                raw_result = _get_pathlike_value(instance)
                segment = str(args[0]) if args else str(kwargs.get("other", ""))
                if raw_result is not None:
                    _set_pathlike_state(result, _join_pathlike_value(raw_result, segment))
            return result

        if isinstance(result, str):
            child = type(instance)()
            _set_pathlike_state(child, result)
            return child

        raw_value = _get_pathlike_value(instance)
        segment = str(args[0]) if args else str(kwargs.get("other", ""))
        if raw_value is not None:
            child = type(instance)()
            _set_pathlike_state(child, _join_pathlike_value(raw_value, segment))
            return child
        return result

    if method_name == "__str__":
        if isinstance(result, str):
            return result
        raw_value = _get_pathlike_value(instance)
        return raw_value if raw_value is not None else result

    if method_name == "__fspath__":
        if isinstance(result, (str, bytes)):
            return result
        raw_value = _get_pathlike_value(instance)
        return raw_value if raw_value is not None else result

    return result


@dataclass(frozen=True)
class ArgumentDetail:
    binding: str
    caller_name: str
    type_name: str
    preview: str


@dataclass(frozen=True)
class GenerationRequest:
    class_name: str
    method_name: str
    signature_key: SignatureKey
    positional: tuple[ArgumentDetail, ...]
    keywords: tuple[ArgumentDetail, ...]
    state_preview: str
    known_methods: tuple[str, ...]
    magic_hint: str | None
    receiver_expression: str | None = None
    expression_source: str | None = None
    statement_source: str | None = None
    comment_hints: tuple[str, ...] = ()
    previous_source: str | None = None
    previous_error: str | None = None

    def build_prompt(self) -> str:
        lines = [
            f"Write Python code for a single method named {self.method_name}.",
            "Return only Python source code.",
            f"Define exactly: def {self.method_name}(self, *args, **kwargs):",
            "Use only self, args, kwargs, local variables, and imports you add yourself.",
            "Use self.state for persistent mutable state when the method needs storage.",
            "Generalize from the sample values; do not hardcode the exact sample inputs unless the method name implies a literal.",
            "Keep the implementation synchronous unless the method name is an async dunder.",
            f"Class name: {self.class_name}",
            f"Current persistent state preview: {self.state_preview}",
            f"Known generated methods: {', '.join(self.known_methods) if self.known_methods else '(none)'}",
        ]

        if self.magic_hint:
            lines.append(f"Python protocol requirement: {self.magic_hint}")

        if (
            self.receiver_expression
            or self.expression_source
            or self.statement_source
            or self.comment_hints
        ):
            lines.append("Observed use-site context:")
            if self.statement_source:
                lines.append(f"- statement: {self.statement_source}")
            if self.expression_source and self.expression_source != self.statement_source:
                lines.append(f"- focused expression: {self.expression_source}")
            if self.receiver_expression:
                lines.append(f"- receiver expression: {self.receiver_expression}")
            for comment_hint in self.comment_hints:
                lines.append(f"- nearby comment hint: {comment_hint}")
            if self.method_name.startswith("__") and self.method_name.endswith("__"):
                lines.append(
                    "Prefer the behavior implied by this concrete use site and its comments when the operator meaning is ambiguous."
                )

        lines.append("Positional arguments for this call:")
        if self.positional:
            for detail in self.positional:
                lines.append(
                    f"- {detail.binding}: caller_name={detail.caller_name}, type={detail.type_name}, preview={detail.preview}"
                )
        else:
            lines.append("- (none)")

        lines.append("Keyword arguments for this call:")
        if self.keywords:
            for detail in self.keywords:
                lines.append(
                    f"- {detail.binding}: caller_name={detail.caller_name}, type={detail.type_name}, preview={detail.preview}"
                )
        else:
            lines.append("- (none)")

        if self.previous_source:
            lines.extend(
                [
                    "The previous attempt failed. Return a corrected full function definition.",
                    "Previous source:",
                    self.previous_source,
                    "Observed error:",
                    self.previous_error or "(missing error)",
                ]
            )

        return "\n".join(lines)


@runtime_checkable
class MethodBackend(Protocol):
    def generate_method(self, request: GenerationRequest) -> str:
        ...


class LLMBackend:
    DEFAULT_MODEL_CANDIDATES = (
#        "openrouter/google/gemini-3.1-flash-lite",
        "openrouter/google/gemma-4-26b-a4b-it:free",
        "openrouter/openai/gpt-oss-20b:free",
        "openrouter/meta-llama/llama-3.2-3b-instruct:free",
    )

    def __init__(
        self,
        model_name: str | None = None,
        *,
        system_prompt: str | None = None,
    ) -> None:
        self.model_name = model_name
        self.system_prompt = system_prompt or (
            "You write concise, correct Python methods. "
            "The method body itself must perform the work directly. "
            "Do not define nested classes or nested functions. "
            "Return only Python source code and no markdown fences."
        )

    def generate_method(self, request: GenerationRequest) -> str:
        prompt = request.build_prompt()
        candidate_models = self._candidate_models()
        errors: list[str] = []

        try:
            import llm
        except ImportError:
            llm = None

        if llm is not None:
            for model_name in candidate_models:
                try:
                    model = llm.get_model(model_name) if model_name else llm.get_model()
                    response = model.prompt(prompt, system=self.system_prompt)
                    return response.text()
                except Exception as exc:
                    label = model_name or "<llm default>"
                    errors.append(f"{label}: {type(exc).__name__}: {exc}")

        for model_name in candidate_models:
            try:
                return self._generate_with_cli(prompt, model_name)
            except Exception as exc:
                label = model_name or "<llm default>"
                errors.append(f"{label}: {type(exc).__name__}: {exc}")

        joined_errors = "\n".join(errors) if errors else "No llm backends were available."
        raise RuntimeError(f"LLMBackend could not generate a method.\n{joined_errors}")

    def _candidate_models(self) -> tuple[str | None, ...]:
        if self.model_name is not None:
            return (self.model_name,)
        return self.DEFAULT_MODEL_CANDIDATES

    def _generate_with_cli(self, prompt: str, model_name: str | None) -> str:
        command = [
            "llm",
            "prompt",
            prompt,
            "--system",
            self.system_prompt,
            "--no-stream",
            "--no-log",
        ]
        if model_name is not None:
            command.extend(["--model", model_name])

        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
        )
        if completed.returncode != 0:
            message = completed.stderr.strip() or completed.stdout.strip() or "llm command failed"
            raise RuntimeError(message)

        response_text = completed.stdout.strip()
        if not response_text:
            raise RuntimeError("llm returned an empty response")
        return response_text


class MappingBackend:
    def __init__(
        self,
        implementations: Mapping[str, str | Callable[[GenerationRequest], str]],
    ) -> None:
        self._implementations = dict(implementations)

    def generate_method(self, request: GenerationRequest) -> str:
        implementation = self._implementations.get(request.method_name)
        if implementation is None:
            raise KeyError(f"No implementation registered for {request.method_name}")
        if callable(implementation):
            return implementation(request)
        return implementation


class GeneratedClassDefinition:
    def __init__(
        self,
        name: str,
        *,
        backend: MethodBackend,
        max_retries: int,
        on_change: Callable[[], None] | None = None,
        generated_sources: Mapping[SignatureKey, str] | None = None,
    ) -> None:
        self.name = name
        self.backend = backend
        self._max_retries = max_retries
        self._on_change = on_change
        self._compiled_methods: dict[SignatureKey, Callable[..., Any]] = {}
        self._generated_sources: dict[SignatureKey, str] = {}
        self._lock = threading.RLock()

        for signature_key, source in (generated_sources or {}).items():
            normalized = _normalize_generated_source(signature_key[0], source)
            self._generated_sources[signature_key] = normalized
            self._compiled_methods[signature_key] = _compile_generated_function(
                signature_key[0],
                normalized,
            )

    def set_backend(self, backend: MethodBackend) -> None:
        self.backend = backend

    def generated_sources(self) -> dict[SignatureKey, str]:
        return dict(self._generated_sources)

    def invoke(
        self,
        instance: Any,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> Any:
        signature_key = _signature_key_from_values(name, args, kwargs)

        with self._lock:
            function = self._compiled_methods.get(signature_key)
            if function is None:
                function = self._generate_and_compile(instance, signature_key, args, kwargs)

        last_error: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                result = function(instance, *args, **kwargs)
                return _coerce_generated_class_result(
                    instance,
                    self.name,
                    name,
                    args,
                    kwargs,
                    result,
                )
            except Exception as exc:
                last_error = exc
                fallback = _coerce_generated_class_result(
                    instance,
                    self.name,
                    name,
                    args,
                    kwargs,
                    _NO_FALLBACK,
                )
                if fallback is not _NO_FALLBACK:
                    return fallback
                if attempt >= self._max_retries - 1:
                    raise
                function = self._repair(instance, signature_key, args, kwargs, exc)

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"Failed to invoke generated class method {self.name}.{name}")

    def _repair(
        self,
        instance: Any,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        error: Exception,
    ) -> Callable[..., Any]:
        source, function = self._synthesize_method(
            instance,
            signature_key,
            args,
            kwargs,
            previous_source=self._generated_sources.get(signature_key),
            previous_error=f"{type(error).__name__}: {error}",
        )
        self._generated_sources[signature_key] = source
        self._compiled_methods[signature_key] = function
        self._notify_change()
        return function

    def _generate_and_compile(
        self,
        instance: Any,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> Callable[..., Any]:
        source, function = self._synthesize_method(instance, signature_key, args, kwargs)
        self._generated_sources[signature_key] = source
        self._compiled_methods[signature_key] = function
        self._notify_change()
        return function

    def _synthesize_method(
        self,
        instance: Any,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        *,
        previous_source: str | None = None,
        previous_error: str | None = None,
    ) -> tuple[str, Callable[..., Any]]:
        last_error: Exception | None = None
        source_hint = previous_source
        error_hint = previous_error

        for attempt in range(self._max_retries):
            request = self._build_request(
                instance,
                signature_key,
                args,
                kwargs,
                previous_source=source_hint,
                previous_error=error_hint,
            )
            source = _normalize_generated_source(
                signature_key[0],
                self.backend.generate_method(request),
            )
            try:
                function = _compile_generated_function(signature_key[0], source)
                return source, function
            except Exception as exc:
                last_error = exc
                if attempt >= self._max_retries - 1:
                    break
                source_hint = source
                error_hint = f"{type(exc).__name__}: {exc}"

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"Failed to synthesize generated class method {self.name}.{signature_key[0]}")

    def _build_request(
        self,
        instance: Any,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        *,
        previous_source: str | None = None,
        previous_error: str | None = None,
    ) -> GenerationRequest:
        call_site = _infer_call_site_insight(signature_key[0], len(args))
        caller_names = call_site.positional_names
        positional = tuple(
            ArgumentDetail(
                binding=f"args[{index}]",
                caller_name=caller_names[index],
                type_name=_qualified_type_name(value),
                preview=_safe_repr(value),
            )
            for index, value in enumerate(args)
        )
        keywords = tuple(
            ArgumentDetail(
                binding=f"kwargs[{key!r}]",
                caller_name=key,
                type_name=_qualified_type_name(value),
                preview=_safe_repr(value),
            )
            for key, value in sorted(kwargs.items())
        )
        known_methods = tuple(sorted({key[0] for key in self._generated_sources}))
        return GenerationRequest(
            class_name=self.name,
            method_name=signature_key[0],
            signature_key=signature_key,
            positional=positional,
            keywords=keywords,
            state_preview=_safe_repr(getattr(instance, "state", {})),
            known_methods=known_methods,
            magic_hint=MAGIC_METHOD_HINTS.get(signature_key[0]),
            receiver_expression=call_site.receiver_expression,
            expression_source=call_site.expression_source,
            statement_source=call_site.statement_source,
            comment_hints=call_site.comment_hints,
            previous_source=previous_source,
            previous_error=previous_error,
        )

    def _notify_change(self) -> None:
        if self._on_change is not None:
            self._on_change()


class MagicGeneratedObject:
    _magic_definition: GeneratedClassDefinition

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        object.__setattr__(self, "state", {})
        if len(args) == 1 and isinstance(args[0], dict) and not kwargs:
            object.__getattribute__(self, "state").update(args[0])
            return
        if args or kwargs:
            type(self)._magic_definition.invoke(self, "__init__", args, kwargs)

    def __repr__(self) -> str:
        return f"{type(self).__name__}(state={_safe_repr(getattr(self, 'state', {}))})"

    def __getattr__(self, name: str) -> Any:
        state = object.__getattribute__(self, "__dict__").get("state")
        if isinstance(state, dict) and name in state:
            return state[name]
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)

        def dynamic_method(*args: Any, **kwargs: Any) -> Any:
            return type(self)._magic_definition.invoke(self, name, args, kwargs)

        dynamic_method.__name__ = name
        dynamic_method.__qualname__ = f"{type(self).__name__}.{name}"
        dynamic_method.__doc__ = f"Dynamically synthesized method placeholder for {type(self).__name__}.{name}."
        return dynamic_method


class Magiclass:
    def __init__(
        self,
        backend: MethodBackend | None = None,
        *,
        persistence_path: str | Path | None = None,
        autosave: bool = True,
        max_retries: int = 3,
        initial_state: Mapping[str, Any] | None = None,
    ) -> None:
        self.backend = backend or LLMBackend()
        self.state: dict[str, Any] = dict(initial_state or {})
        self._compiled_methods: dict[SignatureKey, Callable[..., Any]] = {}
        self._generated_sources: dict[SignatureKey, str] = {}
        self._generated_classes: dict[str, GeneratedClassDefinition] = {}
        self._max_retries = max_retries
        self._lock = threading.RLock()
        self._persistence_path = self._resolve_persistence_path(persistence_path)
        self._autosave = autosave
        self.load()
        if self._autosave:
            self._register_atexit_save()

    def __repr__(self) -> str:
        return (
            f"{type(self).__name__}("
            f"methods={len(self._generated_sources)}, "
            f"state_keys={sorted(map(str, self.state.keys()))}, "
            f"persistence_path={str(self._persistence_path)!r})"
        )

    def __dir__(self) -> list[str]:
        generated_names = {key[0] for key in self._generated_sources}
        generated_class_names = set(self._generated_classes)
        return sorted(set(super().__dir__()) | generated_names | generated_class_names)

    def __getattr__(self, name: str) -> Callable[..., Any]:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)

        def dynamic_method(*args: Any, **kwargs: Any) -> Any:
            return self._invoke(name, args, kwargs)

        dynamic_method.__name__ = name
        dynamic_method.__qualname__ = f"{type(self).__name__}.{name}"
        dynamic_method.__doc__ = f"Dynamically synthesized method placeholder for {name}."
        return dynamic_method

    def __getstate__(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "generated_sources": self._generated_sources,
            "generated_classes": {
                name: definition.generated_sources()
                for name, definition in self._generated_classes.items()
            },
            "persistence_path": str(self._persistence_path),
            "autosave": self._autosave,
            "max_retries": self._max_retries,
        }

    def __setstate__(self, payload: dict[str, Any]) -> None:
        self.backend = LLMBackend()
        self.state = payload["state"]
        self._compiled_methods = {}
        self._generated_sources = payload["generated_sources"]
        self._generated_classes = {}
        self._max_retries = payload["max_retries"]
        self._lock = threading.RLock()
        self._persistence_path = Path(payload["persistence_path"])
        self._autosave = payload["autosave"]
        for key, source in self._generated_sources.items():
            self._compiled_methods[key] = self._compile_method(key[0], source)
        self._load_generated_class_payload(payload.get("generated_classes", {}))
        if self._autosave:
            self._register_atexit_save()

    def generated_sources(self) -> dict[SignatureKey, str]:
        return dict(self._generated_sources)

    def save(self) -> Path:
        payload = {
            "generated_sources": self._generated_sources,
            "state": self.state,
            "class_name": type(self).__qualname__,
            "generated_classes": {
                name: definition.generated_sources()
                for name, definition in self._generated_classes.items()
            },
        }

        path = self._persistence_path
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = path.with_suffix(f"{path.suffix}.tmp")
        with temporary_path.open("wb") as handle:
            pickle.dump(payload, handle)
        temporary_path.replace(path)
        return path

    def write_script(
        self,
        path: str | Path,
        *,
        class_name: str = "FrozenMagiclass",
        source_path: str | Path | None = None,
        preserve_script: bool = True,
    ) -> Path:
        target_path = Path(path)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        resolved_source = Path(source_path).resolve() if source_path is not None else _infer_caller_script_path()
        if preserve_script and resolved_source is not None and resolved_source.exists():
            rendered = self._render_frozen_script(
                resolved_source,
                class_name=class_name,
            )
        else:
            rendered = self._render_explicit_script(
                class_name=class_name,
                include_module_wrappers=True,
            )
        target_path.write_text(rendered, encoding="utf-8")
        return target_path

    def load(self) -> None:
        path = self._persistence_path
        if not path.exists():
            return

        with path.open("rb") as handle:
            payload = pickle.load(handle)

        self.state.update(payload.get("state", {}))
        stored_sources = payload.get("generated_sources", {})
        for key, source in stored_sources.items():
            self._generated_sources[key] = source
            self._compiled_methods[key] = self._compile_method(key[0], source)
        self._load_generated_class_payload(payload.get("generated_classes", {}))

    def define_class(self, name: str) -> type[MagicGeneratedObject]:
        definition = self._generated_classes.get(name)
        if definition is None:
            definition = GeneratedClassDefinition(
                name,
                backend=self.backend,
                max_retries=self._max_retries,
                on_change=self._save_if_enabled,
            )
            self._generated_classes[name] = definition
            self._save_if_enabled()
        else:
            definition.set_backend(self.backend)
        return _bind_generated_class(name, definition)

    def generated_classes(self) -> dict[str, GeneratedClassDefinition]:
        return dict(self._generated_classes)

    def _resolve_persistence_path(self, persistence_path: str | Path | None) -> Path:
        if persistence_path is not None:
            return Path(persistence_path)
        return Path.cwd() / ".magiclass" / f"{type(self).__name__.lower()}.pkl"

    def _register_atexit_save(self) -> None:
        self_reference = weakref.ref(self)

        def _save_if_alive() -> None:
            instance = self_reference()
            if instance is None:
                return
            try:
                instance.save()
            except Exception:
                pass

        atexit.register(_save_if_alive)

    def _load_generated_class_payload(
        self,
        payload: Mapping[str, Mapping[SignatureKey, str]],
    ) -> None:
        for name, generated_sources in payload.items():
            self._generated_classes[name] = GeneratedClassDefinition(
                name,
                backend=self.backend,
                max_retries=self._max_retries,
                on_change=self._save_if_enabled,
                generated_sources=generated_sources,
            )

    def _invoke(self, name: str, args: tuple[Any, ...], kwargs: dict[str, Any]) -> Any:
        signature_key = self._signature_key(name, args, kwargs)

        with self._lock:
            function = self._compiled_methods.get(signature_key)
            if function is None:
                function = self._generate_and_compile(signature_key, args, kwargs)

        last_error: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                result = function(self, *args, **kwargs)
                self._save_if_enabled()
                return result
            except Exception as exc:
                last_error = exc
                if attempt >= self._max_retries - 1:
                    raise
                function = self._repair(signature_key, args, kwargs, exc)

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"Failed to invoke generated method {name}")

    def _repair(
        self,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        error: Exception,
    ) -> Callable[..., Any]:
        source, function = self._synthesize_method(
            signature_key,
            args,
            kwargs,
            previous_source=self._generated_sources.get(signature_key),
            previous_error=f"{type(error).__name__}: {error}",
        )
        self._generated_sources[signature_key] = source
        self._compiled_methods[signature_key] = function
        return function

    def _generate_and_compile(
        self,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> Callable[..., Any]:
        source, function = self._synthesize_method(signature_key, args, kwargs)
        self._generated_sources[signature_key] = source
        self._compiled_methods[signature_key] = function
        return function

    def _synthesize_method(
        self,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        *,
        previous_source: str | None = None,
        previous_error: str | None = None,
    ) -> tuple[str, Callable[..., Any]]:
        last_error: Exception | None = None
        source_hint = previous_source
        error_hint = previous_error

        for attempt in range(self._max_retries):
            request = self._build_request(
                signature_key,
                args,
                kwargs,
                previous_source=source_hint,
                previous_error=error_hint,
            )
            source = self._normalize_source(signature_key[0], self.backend.generate_method(request))
            try:
                function = self._compile_method(signature_key[0], source)
                return source, function
            except Exception as exc:
                last_error = exc
                if attempt >= self._max_retries - 1:
                    break
                source_hint = source
                error_hint = f"{type(exc).__name__}: {exc}"

        if last_error is not None:
            raise last_error
        raise RuntimeError(f"Failed to synthesize method {signature_key[0]}")

    def _build_request(
        self,
        signature_key: SignatureKey,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        *,
        previous_source: str | None = None,
        previous_error: str | None = None,
    ) -> GenerationRequest:
        method_name = signature_key[0]
        call_site = self._infer_caller_names(method_name, len(args), kwargs)
        caller_names = call_site.positional_names
        positional = tuple(
            ArgumentDetail(
                binding=f"args[{index}]",
                caller_name=caller_names[index],
                type_name=_qualified_type_name(value),
                preview=_safe_repr(value),
            )
            for index, value in enumerate(args)
        )
        keywords = tuple(
            ArgumentDetail(
                binding=f"kwargs[{key!r}]",
                caller_name=key,
                type_name=_qualified_type_name(value),
                preview=_safe_repr(value),
            )
            for key, value in sorted(kwargs.items())
        )
        known_methods = tuple(sorted({key[0] for key in self._generated_sources}))
        return GenerationRequest(
            class_name=type(self).__qualname__,
            method_name=method_name,
            signature_key=signature_key,
            positional=positional,
            keywords=keywords,
            state_preview=_safe_repr(self.state),
            known_methods=known_methods,
            magic_hint=MAGIC_METHOD_HINTS.get(method_name),
            receiver_expression=call_site.receiver_expression,
            expression_source=call_site.expression_source,
            statement_source=call_site.statement_source,
            comment_hints=call_site.comment_hints,
            previous_source=previous_source,
            previous_error=previous_error,
        )

    def _infer_caller_names(
        self,
        method_name: str,
        positional_count: int,
        kwargs: dict[str, Any],
    ) -> CallSiteInsight:
        return _infer_call_site_insight(method_name, positional_count)

    def _signature_key(
        self,
        name: str,
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> SignatureKey:
        return _signature_key_from_values(name, args, kwargs)

    def _normalize_source(self, name: str, source: str) -> str:
        return _normalize_generated_source(name, source)

    def _compile_method(self, name: str, source: str) -> Callable[..., Any]:
        return _compile_generated_function(name, source)

    def _save_if_enabled(self) -> None:
        if self._autosave:
            self.save()

    def _validate_generated_source(self, name: str, source: str) -> None:
        _validate_generated_source(name, source)

    def _render_frozen_script(
        self,
        source_path: Path,
        *,
        class_name: str,
    ) -> str:
        source_text = source_path.read_text(encoding="utf-8")
        source_text = self._strip_write_script_calls(source_text)
        runtime_block, alias = self._render_embedded_runtime_block(class_name=class_name)
        frozen = self._replace_magiclass_import(source_text, runtime_block, alias, class_name)
        if frozen is not None:
            return frozen
        return self._insert_runtime_block(source_text, runtime_block)

    def _magiclass_aliases(self, source_text: str) -> tuple[str, ...]:
        import_pattern = re.compile(
            r"^(?P<indent>\s*)import\s+magiclass(?:\s+as\s+(?P<alias>[A-Za-z_][A-Za-z0-9_]*))?\s*$",
            re.MULTILINE,
        )
        aliases = {"magiclass"}
        for match in import_pattern.finditer(source_text):
            aliases.add(match.group("alias") or "magiclass")
        return tuple(sorted(aliases))

    def _strip_write_script_calls(self, source_text: str) -> str:
        try:
            tree = ast.parse(source_text)
        except SyntaxError:
            return source_text

        aliases = set(self._magiclass_aliases(source_text))
        lines = source_text.splitlines()
        replacements: list[tuple[int, int, str]] = []

        for node in ast.walk(tree):
            if not isinstance(node, ast.Expr):
                continue
            call = node.value
            if not isinstance(call, ast.Call):
                continue
            func = call.func
            if not isinstance(func, ast.Attribute) or func.attr != "write_script":
                continue
            target = func.value
            if not isinstance(target, ast.Name) or target.id not in aliases:
                continue
            start = node.lineno - 1
            end = node.end_lineno - 1
            indent = re.match(r"\s*", lines[start]).group(0)
            replacements.append((start, end, indent + "# write_script(...) removed in frozen export"))

        if not replacements:
            return source_text

        for start, end, replacement in sorted(replacements, reverse=True):
            lines[start : end + 1] = [replacement]

        return "\n".join(lines) + ("\n" if source_text.endswith("\n") else "")

    def _replace_magiclass_import(
        self,
        source_text: str,
        runtime_block: str,
        default_alias: str,
        class_name: str,
    ) -> str | None:
        import_pattern = re.compile(
            r"^(?P<indent>\s*)import\s+magiclass(?:\s+as\s+(?P<alias>[A-Za-z_][A-Za-z0-9_]*))?\s*$"
        )
        lines = source_text.splitlines()

        for index, line in enumerate(lines):
            match = import_pattern.match(line)
            if match is None:
                continue

            alias = match.group("alias") or default_alias
            replacement = self._render_embedded_runtime_block(
                class_name=class_name,
                alias=alias,
            )[0].rstrip("\n")
            new_lines = lines[:index] + replacement.splitlines() + lines[index + 1 :]
            return "\n".join(new_lines) + "\n"

        return None

    def _insert_runtime_block(self, source_text: str, runtime_block: str) -> str:
        lines = source_text.splitlines()
        insert_at = 0

        if lines and lines[0].startswith("#!"):
            insert_at = 1

        while insert_at < len(lines):
            line = lines[insert_at]
            if re.match(r"^#.*coding[:=]\s*[-\w.]+", line):
                insert_at += 1
                continue
            if re.match(r"^\s*from\s+__future__\s+import\s+", line):
                insert_at += 1
                continue
            break

        new_lines = lines[:insert_at] + runtime_block.rstrip("\n").splitlines() + [""] + lines[insert_at:]
        return "\n".join(new_lines) + "\n"

    def _render_embedded_runtime_block(
        self,
        *,
        class_name: str,
        alias: str = "magiclass",
    ) -> tuple[str, str]:
        class_blocks = [
            self._render_dispatch_class_source(
                class_name=class_name,
                generated_sources=self._generated_sources,
                initial_state=self.state,
            )
        ]

        generated_class_names = sorted(self._generated_classes)
        for generated_class_name in generated_class_names:
            definition = self._generated_classes[generated_class_name]
            class_blocks.append(
                self._render_dispatch_class_source(
                    class_name=generated_class_name,
                    generated_sources=definition.generated_sources(),
                    initial_state={},
                )
            )

        classes_literal = pprint.pformat(generated_class_names, width=100)
        runtime_parts = [
            "# --- Frozen magiclass runtime ---",
            "import inspect",
            "from pathlib import Path",
            "",
            *class_blocks,
            "",
            f"class {class_name}Module:",
            "    def __init__(self) -> None:",
            f"        object.__setattr__(self, '_default', {class_name}())",
            f"        object.__setattr__(self, '_class_names', {textwrap.indent(classes_literal, '        ').lstrip()})",
        ]

        for generated_class_name in generated_class_names:
            runtime_parts.append(
                f"        object.__setattr__(self, {generated_class_name!r}, {generated_class_name})"
            )

        runtime_parts.extend(
            [
                "",
                "    @property",
                "    def state(self):",
                "        return self._default.state",
                "",
                "    def get_default_instance(self):",
                "        return self._default",
                "",
                "    def define_class(self, name):",
                "        if name in self._class_names:",
                "            return getattr(self, name)",
                "        raise AttributeError(name)",
                "",
                "    def class_placeholder(self):",
                "        return type",
                "",
                "    def save(self):",
                "        return None",
                "",
                "    def write_script(self, path, *args, **kwargs):",
                "        raise RuntimeError(",
                "            'Frozen magiclass scripts cannot write_script(); rerun the original source script.'",
                "        )",
                "",
                "    def __getattr__(self, name):",
                "        if name in self._class_names:",
                "            return getattr(self, name)",
                "        return getattr(self._default, name)",
                "",
                "    def __setattr__(self, name, value):",
                "        if name in {'_default', '_class_names'}:",
                "            object.__setattr__(self, name, value)",
                "            return",
                "        if value is type and name in self._class_names:",
                "            object.__setattr__(self, name, getattr(self, name))",
                "            return",
                "        object.__setattr__(self, name, value)",
                "",
                f"{alias} = {class_name}Module()",
            ]
        )

        return "\n".join(runtime_parts) + "\n", alias

    def _render_dispatch_class_source(
        self,
        *,
        class_name: str,
        generated_sources: Mapping[SignatureKey, str],
        initial_state: Mapping[str, Any],
    ) -> str:
        groups: dict[str, list[tuple[SignatureKey, str]]] = {}
        for signature_key, source in generated_sources.items():
            groups.setdefault(signature_key[0], []).append((signature_key, source))

        dispatch_table: dict[str, dict[tuple[tuple[str, ...], tuple[tuple[str, str], ...]], str]] = {}
        helper_blocks: list[str] = []

        for method_name in sorted(groups):
            dispatch_table[method_name] = {}
            variants = sorted(groups[method_name], key=lambda item: item[0])
            for index, (signature_key, source) in enumerate(variants):
                helper_name = self._export_helper_name(method_name, index)
                dispatch_table[method_name][(signature_key[1], signature_key[2])] = helper_name
                helper_blocks.append(self._rename_generated_function(source, helper_name))

        state_literal = pprint.pformat(dict(initial_state), sort_dicts=True, width=100)
        dispatch_literal = pprint.pformat(dispatch_table, sort_dicts=True, width=100)
        public_methods = [method_name for method_name in sorted(groups) if method_name != "__init__"]
        pathlike_literal = "True" if _is_pathlike_class_name(class_name) else "False"

        class_parts = [
            f"class {class_name}:",
            f"    _PATHLIKE = {pathlike_literal}",
            f"    _METHOD_DISPATCH = {textwrap.indent(dispatch_literal, '    ').lstrip()}",
            "",
            "    def __init__(self, *args, **kwargs) -> None:",
            f"        self.state = {textwrap.indent(state_literal, '        ').lstrip()}",
            "        if len(args) == 1 and isinstance(args[0], dict) and not kwargs:",
            "            self.state.update(args[0])",
            "            return",
            "        if (args or kwargs) and '__init__' in self._METHOD_DISPATCH:",
            "            self._dispatch('__init__', args, kwargs)",
            "        self._coerce_magic_result('__init__', None, args, kwargs)",
            "",
            "    def __getattr__(self, name):",
            "        state = self.__dict__.get('state')",
            "        if isinstance(state, dict) and name in state:",
            "            return state[name]",
            "        raise AttributeError(name)",
            "",
            "    def _set_pathlike_state(self, value):",
            "        self.state['_path_value'] = value",
            "        self.state['parts'] = [part for part in value.split('/') if part]",
            "        self.state['is_absolute'] = value.startswith('/')",
            "",
            "    def _get_pathlike_value(self):",
            "        raw_value = self.state.get('_path_value')",
            "        if isinstance(raw_value, str):",
            "            return raw_value",
            "        parts = self.state.get('parts')",
            "        if isinstance(parts, list):",
            "            prefix = '/' if self.state.get('is_absolute') else ''",
            "            return prefix + '/'.join(str(part) for part in parts)",
            "        return None",
            "",
            "    def _join_pathlike_value(self, base, segment):",
            "        if not base:",
            "            return segment",
            "        if base.endswith('/'):",
            "            return base.rstrip('/') + '/' + segment.lstrip('/')",
            "        return base + '/' + segment.lstrip('/')",
            "",
            "    def _coerce_magic_result(self, name, result, args, kwargs):",
            "        if not self._PATHLIKE:",
            "            return result",
            "        if name == '__init__':",
            "            raw = args[0] if args else kwargs.get('path') or kwargs.get('value')",
            "            if raw is not None and self._get_pathlike_value() is None:",
            "                self._set_pathlike_state(str(raw))",
            "            return result",
            "        if name == '__truediv__':",
            "            if isinstance(result, type(self)):",
            "                if result._get_pathlike_value() is None:",
            "                    raw_value = self._get_pathlike_value()",
            "                    segment = str(args[0]) if args else str(kwargs.get('other', ''))",
            "                    if raw_value is not None:",
            "                        result._set_pathlike_state(result._join_pathlike_value(raw_value, segment))",
            "                return result",
            "            if isinstance(result, str):",
            "                child = type(self)()",
            "                child._set_pathlike_state(result)",
            "                return child",
            "            raw_value = self._get_pathlike_value()",
            "            segment = str(args[0]) if args else str(kwargs.get('other', ''))",
            "            if raw_value is not None:",
            "                child = type(self)()",
            "                child._set_pathlike_state(child._join_pathlike_value(raw_value, segment))",
            "                return child",
            "            return result",
            "        if name in {'__str__', '__fspath__'}:",
            "            if isinstance(result, (str, bytes)):",
            "                return result",
            "            raw_value = self._get_pathlike_value()",
            "            if raw_value is not None:",
            "                return raw_value",
            "        return result",
            "",
            "    @staticmethod",
            "    def _qualified_type_name(value):",
            "        cls = type(value)",
            '        return f"{cls.__module__}.{cls.__qualname__}"',
            "",
            "    @classmethod",
            "    def _signature_key(cls, args, kwargs):",
            "        positional_types = tuple(cls._qualified_type_name(value) for value in args)",
            "        keyword_types = tuple(",
            "            sorted((key, cls._qualified_type_name(value)) for key, value in kwargs.items())",
            "        )",
            "        return positional_types, keyword_types",
            "",
            "    def _dispatch(self, name, args, kwargs):",
            "        method_table = self._METHOD_DISPATCH.get(name, {})",
            "        signature_key = self._signature_key(args, kwargs)",
            "        helper_name = method_table.get(signature_key)",
            "        if helper_name is None:",
            "            raise TypeError(f'No exported implementation for {name} with signature {signature_key!r}')",
            "        result = getattr(self, helper_name)(*args, **kwargs)",
            "        return self._coerce_magic_result(name, result, args, kwargs)",
            "",
            "    async def _dispatch_async(self, name, args, kwargs):",
            "        result = self._dispatch(name, args, kwargs)",
            "        if inspect.isawaitable(result):",
            "            return await result",
            "        return result",
        ]

        for method_name in public_methods:
            class_parts.extend(
                [
                    "",
                    textwrap.indent(self._render_export_dispatcher(method_name), "    "),
                ]
            )

        for helper_block in helper_blocks:
            class_parts.extend(
                [
                    "",
                    textwrap.indent(helper_block, "    "),
                ]
            )

        return "\n".join(class_parts)

    def _render_explicit_script(
        self,
        *,
        class_name: str,
        include_module_wrappers: bool,
    ) -> str:
        groups: dict[str, list[tuple[SignatureKey, str]]] = {}
        for signature_key, source in self._generated_sources.items():
            groups.setdefault(signature_key[0], []).append((signature_key, source))

        dispatch_table: dict[str, dict[tuple[tuple[str, ...], tuple[tuple[str, str], ...]], str]] = {}
        public_methods: list[str] = []
        helper_blocks: list[str] = []

        for method_name in sorted(groups):
            public_methods.append(method_name)
            dispatch_table[method_name] = {}
            variants = sorted(groups[method_name], key=lambda item: item[0])
            for index, (signature_key, source) in enumerate(variants):
                helper_name = self._export_helper_name(method_name, index)
                dispatch_table[method_name][(signature_key[1], signature_key[2])] = helper_name
                helper_blocks.append(self._rename_generated_function(source, helper_name))

        state_literal = pprint.pformat(self.state, sort_dicts=True, width=100)
        dispatch_literal = pprint.pformat(dispatch_table, sort_dicts=True, width=100)

        class_parts = [
            "from __future__ import annotations",
            "",
            "import inspect",
            "",
            "",
            f"class {class_name}:",
            f"    _METHOD_DISPATCH = {textwrap.indent(dispatch_literal, '    ').lstrip()}",
            "",
            "    def __init__(self) -> None:",
            f"        self.state = {textwrap.indent(state_literal, '        ').lstrip()}",
            "",
            "    @staticmethod",
            "    def _qualified_type_name(value):",
            "        cls = type(value)",
            '        return f"{cls.__module__}.{cls.__qualname__}"',
            "",
            "    @classmethod",
            "    def _signature_key(cls, args, kwargs):",
            "        positional_types = tuple(cls._qualified_type_name(value) for value in args)",
            "        keyword_types = tuple(",
            "            sorted((key, cls._qualified_type_name(value)) for key, value in kwargs.items())",
            "        )",
            "        return positional_types, keyword_types",
            "",
            "    def _dispatch(self, name, args, kwargs):",
            "        method_table = self._METHOD_DISPATCH.get(name, {})",
            "        signature_key = self._signature_key(args, kwargs)",
            "        helper_name = method_table.get(signature_key)",
            "        if helper_name is None:",
            '            raise TypeError(f"No exported implementation for {name} with signature {signature_key!r}")',
            "        return getattr(self, helper_name)(*args, **kwargs)",
            "",
            "    async def _dispatch_async(self, name, args, kwargs):",
            "        result = self._dispatch(name, args, kwargs)",
            "        if inspect.isawaitable(result):",
            "            return await result",
            "        return result",
        ]

        for method_name in public_methods:
            class_parts.extend(
                [
                    "",
                    textwrap.indent(self._render_export_dispatcher(method_name), "    "),
                ]
            )

        for helper_block in helper_blocks:
            class_parts.extend(
                [
                    "",
                    textwrap.indent(helper_block, "    "),
                ]
            )

        module_parts = ["\n".join(class_parts)]

        if include_module_wrappers:
            module_parts.extend(
                [
                    "",
                    "",
                    f"_DEFAULT = {class_name}()",
                    "state = _DEFAULT.state",
                    "",
                    "def get_default_instance():",
                    "    return _DEFAULT",
                ]
            )
            for method_name in public_methods:
                if method_name.startswith("__") and method_name.endswith("__"):
                    continue
                module_parts.extend(
                    [
                        "",
                        f"def {method_name}(*args, **kwargs):",
                        f"    return _DEFAULT.{method_name}(*args, **kwargs)",
                    ]
                )

        return "\n".join(module_parts) + "\n"

    def _export_helper_name(self, method_name: str, index: int) -> str:
        sanitized = re.sub(r"\W", "_", method_name)
        return f"_magiclass_{sanitized}_{index}"

    def _rename_generated_function(self, source: str, new_name: str) -> str:
        lines = source.splitlines()
        if not lines:
            raise ValueError("Generated source was empty")

        first_line = lines[0]
        if first_line.startswith("async def "):
            prefix = "async def"
        elif first_line.startswith("def "):
            prefix = "def"
        else:
            raise ValueError(f"Unsupported generated function header: {first_line!r}")

        lines[0] = re.sub(
            r"^(async\s+def|def)\s+[A-Za-z_][A-Za-z0-9_]*\s*\(",
            f"{prefix} {new_name}(",
            first_line,
            count=1,
        )
        return "\n".join(lines)

    def _render_export_dispatcher(self, method_name: str) -> str:
        if method_name in ASYNC_MAGIC_METHODS:
            return (
                f"async def {method_name}(self, *args, **kwargs):\n"
                f"    return await self._dispatch_async({method_name!r}, args, kwargs)"
            )
        return (
            f"def {method_name}(self, *args, **kwargs):\n"
            f"    return self._dispatch({method_name!r}, args, kwargs)"
        )


def ast_parse_call(source: str) -> Any:
    import ast

    module = ast.parse(source, mode="exec")
    node = module.body[0]
    expression = None
    if isinstance(node, ast.Expr):
        expression = node.value
    elif isinstance(node, ast.Assign):
        expression = node.value

    if not isinstance(expression, ast.Call):
        return None

    func = expression.func
    if not isinstance(func, ast.Attribute):
        return None

    return expression


def _install_sync_magic(name: str) -> None:
    def method(self: Magiclass, *args: Any, **kwargs: Any) -> Any:
        return self._invoke(name, args, kwargs)

    method.__name__ = name
    setattr(Magiclass, name, method)


def _install_async_magic(name: str) -> None:
    async def method(self: Magiclass, *args: Any, **kwargs: Any) -> Any:
        result = self._invoke(name, args, kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    method.__name__ = name
    setattr(Magiclass, name, method)


def _install_generated_sync_magic(name: str) -> None:
    def method(self: MagicGeneratedObject, *args: Any, **kwargs: Any) -> Any:
        return type(self)._magic_definition.invoke(self, name, args, kwargs)

    method.__name__ = name
    setattr(MagicGeneratedObject, name, method)


def _install_generated_async_magic(name: str) -> None:
    async def method(self: MagicGeneratedObject, *args: Any, **kwargs: Any) -> Any:
        result = type(self)._magic_definition.invoke(self, name, args, kwargs)
        if inspect.isawaitable(result):
            return await result
        return result

    method.__name__ = name
    setattr(MagicGeneratedObject, name, method)


for _name in SYNC_MAGIC_METHODS:
    _install_sync_magic(_name)
    _install_generated_sync_magic(_name)

for _name in ASYNC_MAGIC_METHODS:
    _install_async_magic(_name)
    _install_generated_async_magic(_name)


_GENERATED_CLASS_TYPES: dict[str, type[MagicGeneratedObject]] = {}


def _bind_generated_class(
    name: str,
    definition: GeneratedClassDefinition,
) -> type[MagicGeneratedObject]:
    existing = _GENERATED_CLASS_TYPES.get(name)
    if existing is not None and getattr(existing, "_magic_definition", None) is definition:
        return existing

    namespace = {
        "__module__": __name__,
        "_magic_definition": definition,
    }
    generated_class = type(name, (MagicGeneratedObject,), namespace)
    _GENERATED_CLASS_TYPES[name] = generated_class
    module = sys.modules.get(__name__)
    if module is not None:
        types.ModuleType.__setattr__(module, name, generated_class)
    return generated_class


def _clear_generated_class_bindings() -> None:
    module = sys.modules.get(__name__)
    if module is not None:
        for name in list(_GENERATED_CLASS_TYPES):
            module.__dict__.pop(name, None)
    _GENERATED_CLASS_TYPES.clear()


def define_class(name: str) -> type[MagicGeneratedObject]:
    return get_default_instance().define_class(name)


def class_placeholder() -> object:
    return _CLASS_PLACEHOLDER


class _MagiclassModule(types.ModuleType):
    def __getattr__(self, name: str) -> Any:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        if name and name[0].isupper():
            return get_default_instance().define_class(name)
        return getattr(get_default_instance(), name)

    def __setattr__(self, name: str, value: Any) -> None:
        if name.startswith("_") or name in {
            "__class__",
            "__dict__",
            "__doc__",
            "__file__",
            "__loader__",
            "__name__",
            "__package__",
            "__spec__",
            "__all__",
        }:
            return types.ModuleType.__setattr__(self, name, value)
        if value is type or value is _CLASS_PLACEHOLDER:
            generated_class = get_default_instance().define_class(name)
            return types.ModuleType.__setattr__(self, name, generated_class)
        return types.ModuleType.__setattr__(self, name, value)

    def __dir__(self) -> list[str]:
        return sorted(
            set(types.ModuleType.__dir__(self))
            | set(dir(get_default_instance()))
            | set(_GENERATED_CLASS_TYPES)
        )


def get_default_instance() -> Magiclass:
    global _DEFAULT_INSTANCE
    with _DEFAULT_INSTANCE_LOCK:
        if _DEFAULT_INSTANCE is None:
            _DEFAULT_INSTANCE = Magiclass()
        return _DEFAULT_INSTANCE


def configure_default(
    backend: MethodBackend | None = None,
    *,
    persistence_path: str | Path | None = None,
    autosave: bool = True,
    max_retries: int = 3,
    initial_state: Mapping[str, Any] | None = None,
) -> Magiclass:
    global _DEFAULT_INSTANCE
    with _DEFAULT_INSTANCE_LOCK:
        _clear_generated_class_bindings()
        _DEFAULT_INSTANCE = Magiclass(
            backend=backend,
            persistence_path=persistence_path,
            autosave=autosave,
            max_retries=max_retries,
            initial_state=initial_state,
        )
        return _DEFAULT_INSTANCE


def save() -> Path:
    return get_default_instance().save()


def write_script(
    path: str | Path,
    *,
    class_name: str = "FrozenMagiclass",
    source_path: str | Path | None = None,
    preserve_script: bool = True,
) -> Path:
    return get_default_instance().write_script(
        path,
        class_name=class_name,
        source_path=source_path,
        preserve_script=preserve_script,
    )


def load() -> Magiclass:
    instance = get_default_instance()
    instance.load()
    return instance


def reset_default() -> Magiclass:
    global _DEFAULT_INSTANCE
    with _DEFAULT_INSTANCE_LOCK:
        _clear_generated_class_bindings()
        _DEFAULT_INSTANCE = None
    return get_default_instance()


__all__ = [
    "class_placeholder",
    "configure_default",
    "define_class",
    "GenerationRequest",
    "get_default_instance",
    "LLMBackend",
    "load",
    "MagicGeneratedObject",
    "Magiclass",
    "MAGIC_METHOD_HINTS",
    "MappingBackend",
    "MethodBackend",
    "reset_default",
    "save",
    "write_script",
]


sys.modules[__name__].__class__ = _MagiclassModule
