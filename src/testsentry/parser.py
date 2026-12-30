"""Parse Python test files into test inventories. Code is never executed."""
import ast
import copy
from typing import List, Optional, Set

from .models import Assertion, TestCase

FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)

SKIP_NAMES = {
    "skip": "skip",
    "skipTest": "skip",
    "SkipTest": "skip",
    "importorskip": "skipif",
    "skipif": "skipif",
    "skipIf": "skipif",
    "skipUnless": "skipif",
    "xfail": "xfail",
    "expectedFailure": "xfail",
}
SKIP_OWNERS = {"pytest", "pytest.mark", "unittest", "self", "cls", "mark", ""}

MOCK_STRENGTH = {
    "assert_called": 1.0,
    "assert_awaited": 1.0,
    "assert_any_call": 2.0,
    "assert_any_await": 2.0,
    "assert_called_once": 2.0,
    "assert_awaited_once": 2.0,
    "assert_has_calls": 2.0,
    "assert_has_awaits": 2.0,
    "assert_called_with": 2.5,
    "assert_awaited_with": 2.5,
    "assert_not_called": 3.0,
    "assert_not_awaited": 3.0,
    "assert_called_once_with": 3.0,
    "assert_awaited_once_with": 3.0,
}

# unittest method -> (strength, number of positional values it compares)
UNITTEST = {
    "assertEqual": (3, 2),
    "assertIs": (3, 2),
    "assertIsNone": (3, 1),
    "assertListEqual": (3, 2),
    "assertDictEqual": (3, 2),
    "assertSetEqual": (3, 2),
    "assertTupleEqual": (3, 2),
    "assertSequenceEqual": (3, 2),
    "assertMultiLineEqual": (3, 2),
    "assertCountEqual": (2.5, 2),
    "assertAlmostEqual": (3, 2),
    "assertFalse": (2, 1),
    "assertIn": (2, 2),
    "assertNotIn": (2, 2),
    "assertGreater": (2, 2),
    "assertGreaterEqual": (2, 2),
    "assertLess": (2, 2),
    "assertLessEqual": (2, 2),
    "assertRegex": (2, 2),
    "assertNotRegex": (2, 2),
    "assertNotEqual": (1.5, 2),
    "assertIsNot": (1.5, 2),
    "assertTrue": (1, 1),
    "assertIsNotNone": (1, 1),
    "assertIsInstance": (1, 2),
    "assertNotIsInstance": (1, 2),
}


def parse_file(path: str, source: str) -> List[TestCase]:
    """Return the tests defined in a module. Raises SyntaxError."""
    tree = ast.parse(source, filename=path)
    module_marks = _module_markers(tree)
    tests = {}

    def visit(body, class_name: Optional[str], marks: Set[str]):
        for node in body:
            if isinstance(node, FUNCTIONS) and node.name.startswith("test"):
                # A later definition replaces an earlier one, as in Python.
                tests[(class_name, node.name)] = _build(path, class_name, node, marks)
            elif isinstance(node, ast.ClassDef):
                name = f"{class_name}::{node.name}" if class_name else node.name
                inherited = marks | _decorator_markers(node) | _pytestmark(node.body)
                visit(node.body, name, inherited)
            elif isinstance(node, (ast.If, ast.Try, ast.With)):
                for attr in ("body", "orelse", "finalbody"):
                    visit(getattr(node, attr, []), class_name, marks)
                for handler in getattr(node, "handlers", []):
                    visit(handler.body, class_name, marks)

    visit(tree.body, None, module_marks)
    return list(tests.values())


def dotted(node) -> str:
    """'pytest.mark.skip' for the matching expression, '' parts for the rest."""
    if isinstance(node, ast.Call):
        return dotted(node.func)
    if isinstance(node, ast.Attribute):
        owner = dotted(node.value)
        return f"{owner}.{node.attr}" if owner else node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def _skip_marker(node) -> Optional[str]:
    owner, _, name = dotted(node).rpartition(".")
    return SKIP_NAMES.get(name) if owner in SKIP_OWNERS else None


def _decorator_markers(node) -> Set[str]:
    return {m for m in map(_skip_marker, node.decorator_list) if m}


def _pytestmark(body) -> Set[str]:
    marks = set()
    for node in body:
        if isinstance(node, ast.Assign) and any(dotted(t) == "pytestmark" for t in node.targets):
            values = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            marks |= {m for m in map(_skip_marker, values) if m}
    return marks


def _module_markers(tree) -> Set[str]:
    marks = _pytestmark(tree.body)
    # pytest.skip(..., allow_module_level=True) and pytest.importorskip(...)
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for call in ast.walk(node):
            if isinstance(call, ast.Call) and dotted(call) in ("pytest.skip", "pytest.importorskip", "pytest.xfail"):
                marks.add(_skip_marker(call))
    return marks


def _build(path, class_name, node, inherited) -> TestCase:
    start = min([node.lineno] + [d.lineno for d in node.decorator_list])
    test = TestCase(
        file=path,
        class_name=class_name,
        name=node.name,
        markers=inherited | _decorator_markers(node),
        line=node.lineno,
        start=start,
        end=node.end_lineno or node.lineno,
        fingerprint=_fingerprint(node),
    )
    for stmt in node.body:
        for child in ast.walk(stmt):
            if isinstance(child, ast.Assert):
                test.assertions.extend(_from_assert(child.test, child.lineno))
            elif isinstance(child, ast.Call):
                found = _from_call(child)
                if found:
                    test.assertions.append(found)
                marker = _skip_marker(child)
                if marker and "." in dotted(child):
                    test.markers.add(marker)
            elif isinstance(child, ast.Raise) and child.exc is not None:
                if _skip_marker(child.exc):
                    test.markers.add("skip")
    test.assertions.sort(key=lambda a: a.line)
    return test


def _fingerprint(node) -> str:
    """Empty for bodies too trivial to identify a test by."""
    body = copy.copy(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]  # docstring
    if all(isinstance(s, ast.Pass) for s in body):
        return ""
    return "\n".join(ast.dump(s) for s in body)


def _src(node) -> str:
    return ast.unparse(node)


def _is_constant(node) -> bool:
    try:
        ast.literal_eval(node)
        return True
    except (ValueError, TypeError, SyntaxError):
        return False


def _number(node) -> Optional[float]:
    try:
        value = ast.literal_eval(node)
    except (ValueError, TypeError, SyntaxError):
        return None
    return value if isinstance(value, (int, float)) else None


def _approx(node):
    """Tolerance of a pytest.approx(...) call, else None."""
    if not (isinstance(node, ast.Call) and dotted(node).rpartition(".")[2] == "approx"):
        return None
    args = dict(zip(("expected", "rel", "abs"), node.args))
    args.update({k.arg: k.value for k in node.keywords if k.arg})
    rel = _number(args["rel"]) if "rel" in args else None
    abs_ = _number(args["abs"]) if "abs" in args else None
    return ("approx", rel, abs_)


def _len_arg(node):
    if isinstance(node, ast.Call) and dotted(node) == "len" and len(node.args) == 1:
        return node.args[0]
    return None


def _classify(expr):
    """Return (subject, strength, tolerance) for the expression of an assert."""
    if isinstance(expr, ast.Constant):
        return "", 0 if expr.value else 3, None
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, ast.Not):
        return _src(expr.operand), 2, None
    if isinstance(expr, ast.BoolOp):  # only "or" reaches here
        parts = [_classify(v) for v in expr.values]
        weakest = min(p[1] for p in parts)
        if any(p[1] == 0 for p in parts):
            return "", 0, None
        return parts[0][0], min(weakest, 2), None
    if isinstance(expr, ast.Call):
        name = dotted(expr).rpartition(".")[2]
        if name == "isinstance" and expr.args:
            return _src(expr.args[0]), 1, None
        if name in ("isclose", "allclose") and expr.args:
            return _src(expr.args[0]), 2.5, None
        return _src(expr), 1, None
    if isinstance(expr, ast.Compare):
        left, op, right = expr.left, expr.ops[0], expr.comparators[0]
        if len(expr.ops) > 1:  # 0 < x < 10
            return _src(right), 2, None
        if isinstance(op, (ast.In, ast.NotIn)):
            return _src(right), 2, None
        if _is_constant(left) and not _is_constant(right):
            left, right = right, left
        tolerance = _approx(right) or _approx(left)
        if _approx(left):
            left, right = right, left
        measured = _len_arg(left)
        subject = _src(measured if measured is not None else left)
        if isinstance(op, (ast.Eq, ast.Is)):
            strength = 2.5 if measured is not None else 3
        elif isinstance(op, (ast.NotEq, ast.IsNot)):
            none = isinstance(right, ast.Constant) and right.value is None
            strength = 1 if none else 1.5
        else:
            strength = 2
        return subject, strength, tolerance
    return _src(expr), 1, None


def _from_assert(expr, line) -> List[Assertion]:
    if isinstance(expr, ast.BoolOp) and isinstance(expr.op, ast.And):
        return [a for v in expr.values for a in _from_assert(v, line)]
    subject, strength, tolerance = _classify(expr)
    return [Assertion("assert", "assert " + _src(expr), subject, strength, line, tolerance)]


def _from_call(call) -> Optional[Assertion]:
    full = dotted(call)
    owner, _, name = full.rpartition(".")
    expr = _src(call)
    line = call.lineno

    if name in ("raises", "warns", "assertRaises", "assertRaisesRegex", "assertWarns", "assertWarnsRegex"):
        if not call.args:
            exc = next((k.value for k in call.keywords if k.arg and k.arg.startswith("expected")), None)
        else:
            exc = call.args[0]
        if exc is None:
            return None
        items = exc.elts if isinstance(exc, ast.Tuple) else [exc]
        names = tuple(dotted(i).rpartition(".")[2] for i in items)
        return Assertion("raises", expr, "", 2, line, exceptions=names)

    if name in MOCK_STRENGTH and owner:
        return Assertion("mock", expr, owner, MOCK_STRENGTH[name], line)

    if name in UNITTEST and owner in ("self", "cls"):
        strength, arity = UNITTEST[name]
        args = call.args[:arity]
        if not args:
            return Assertion("assert", expr, "", strength, line)
        if name in ("assertTrue", "assertFalse"):
            if isinstance(args[0], ast.Constant):
                return Assertion("assert", expr, "", 0, line)
            if name == "assertTrue":
                # assertTrue(a == b) is as strict as assert a == b
                subject, strength, tolerance = _classify(args[0])
                return Assertion("assert", expr, subject, strength, line, tolerance)
        if name in ("assertIn", "assertNotIn") and len(args) == 2:
            subject_node = args[1]
        elif len(args) == 2 and _is_constant(args[0]) and not _is_constant(args[1]):
            subject_node = args[1]
        else:
            subject_node = args[0]
        measured = _len_arg(subject_node)
        if measured is not None:
            subject_node = measured
            strength = min(strength, 2.5)
        tolerance = _almost(call) if name == "assertAlmostEqual" else None
        if tolerance is None:
            tolerance = next((t for t in map(_approx, args) if t), None)
        return Assertion("assert", expr, _src(subject_node), strength, line, tolerance)

    # numpy.testing.assert_*, assert_that and project helpers
    if name.startswith("assert"):
        subject = _src(call.args[0]) if call.args else ""
        return Assertion("assert", expr, subject, 2, line)
    if full == "pytest.fail":
        return Assertion("assert", expr, "", 3, line)
    return None


def _almost(call):
    keywords = {k.arg: k.value for k in call.keywords if k.arg}
    delta = keywords.get("delta")
    if delta is not None:
        value = _number(delta)
        return None if value is None else ("almost", value)
    places = keywords.get("places", call.args[2] if len(call.args) > 2 else None)
    value = 7 if places is None else _number(places)
    return None if value is None else ("almost", 0.5 * 10 ** -value)
