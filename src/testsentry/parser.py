"""Parse Python test files into test inventories."""
import ast
from typing import List
from .models import TestCase, Assertion


def parse_file(path: str, source: str) -> List[TestCase]:
    tree = ast.parse(source)
    tests: List[TestCase] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("test_") or node.name.startswith("test"):
                tests.append(_build(path, None, node))
    # classes
    for cls in [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]:
        for node in cls.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
                tests.append(_build(path, cls.name, node))
    return tests


def _build(path, class_name, node) -> TestCase:
    tc = TestCase(file=path, class_name=class_name, name=node.name)
    for stmt in ast.walk(node):
        if isinstance(stmt, ast.Assert):
            tc.assertions.append(Assertion(kind="assert", expr=ast.unparse(stmt.test) if hasattr(ast, "unparse") else ""))
        # detect skip/xfail decorators
        for dec in node.decorator_list:
            name = _decorator_name(dec)
            if name in ("skip", "skipif", "xfail"):
                if name == "xfail":
                    tc.xfail = True
                else:
                    tc.skipped = True
    return tc


def _decorator_name(dec) -> str:
    if isinstance(dec, ast.Name):
        return dec.id
    if isinstance(dec, ast.Attribute):
        return dec.attr
    if isinstance(dec, ast.Call):
        return _decorator_name(dec.func)
    return ""
