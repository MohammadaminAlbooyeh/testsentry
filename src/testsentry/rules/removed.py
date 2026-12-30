"""TS001: test function or file removed."""
from .base import finding


def check(removed_tests, deleted_files=()):
    out = []
    by_file = {}
    for test in removed_tests:
        by_file.setdefault(test.file, []).append(test)
    for path, tests in by_file.items():
        if path in deleted_files:
            names = ", ".join(t.qualname for t in tests)
            out.append(finding("TS001", path, "", f"Test file removed with {len(tests)} test(s): {names}"))
        else:
            out += [finding("TS001", path, t.qualname, "Test removed") for t in tests]
    return out
