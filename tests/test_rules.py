from pathlib import Path

import pytest

from testsentry.analyzer import analyze

FIXTURES = Path(__file__).parent / "fixtures"


def compare(old, new, path="tests/test_x.py"):
    findings, _, _ = analyze({path: (old, new)}, {})
    return [f.rule for f in findings]


def compare_ci(old, new, path=".github/workflows/ci.yml"):
    findings, _, _ = analyze({}, {path: (old, new)})
    return [f.rule for f in findings]


def body(*lines):
    return "def test_a(self):\n" + "".join(f"    {line}\n" for line in lines)


@pytest.mark.parametrize("rule, suffix, path", [
    ("TS001", "py", None), ("TS002", "py", None), ("TS003", "py", None),
    ("TS004", "py", None), ("TS005", "py", None), ("TS006", "py", None),
    ("TS007", "toml", "pyproject.toml"), ("TS008", "yml", ".github/workflows/ci.yml"),
])
def test_fixture_pairs(rule, suffix, path):
    old = (FIXTURES / rule / f"before.{suffix}").read_text()
    new = (FIXTURES / rule / f"after.{suffix}").read_text()
    run = compare if suffix == "py" else (lambda a, b: compare_ci(a, b, path))
    assert run(old, new) == [rule]
    assert run(old, old) == []


@pytest.mark.parametrize("old, new", [
    ("assert x == 1", "assert x"),
    ("assert x == 1", "assert isinstance(x, int)"),
    ("assert x == 1", "assert True"),
    ("assert x == 1", "assert x == 1 or True"),
    ("assert len(x) == 3", "assert len(x) > 0"),
    ("assert x == [1, 2]", "assert len(x) == 2"),
    ("self.assertEqual(x, 1)", "self.assertIsNotNone(x)"),
    ("self.assertEqual(x, 1)", "self.assertTrue(x)"),
    ("m.assert_called_once_with(1)", "m.assert_called()"),
])
def test_weaker_assertions(old, new):
    assert compare(body(old), body(new)) == ["TS004"]


@pytest.mark.parametrize("old, new", [
    ("assert x == 1", "assert x == 2"),
    ("assert x", "assert x == 1"),
    ("assert x == 1", "assert 1 == x"),
    ("self.assertTrue(x == 1)", "self.assertEqual(x, 1)"),
    ("self.assertEqual(x, 1)", "assert x == 1"),
    ("assert x == pytest.approx(1, rel=0.1)", "assert x == pytest.approx(1)"),
    ("assert x == pytest.approx(1, abs=0.5)", "assert x == pytest.approx(1)"),
])
def test_not_weaker(old, new):
    assert compare(body(old), body(new)) == []


@pytest.mark.parametrize("old, new", [
    ("self.assertAlmostEqual(x, 1)", "self.assertAlmostEqual(x, 1, places=2)"),
    ("self.assertAlmostEqual(x, 1, delta=0.1)", "self.assertAlmostEqual(x, 1, delta=1)"),
    ("assert x == pytest.approx(1)", "assert x == pytest.approx(1, abs=0.5)"),
    ("assert x == 1.5", "assert x == pytest.approx(1.5)"),
])
def test_larger_tolerance(old, new):
    assert compare(body(old), body(new)) == ["TS006"]


def test_assert_raises_widened():
    old = body("self.assertRaises(KeyError, f)")
    assert compare(old, body("self.assertRaises(Exception, f)")) == ["TS005"]


def test_adding_tests_and_assertions_is_clean():
    old = body("assert x == 1")
    new = body("assert x == 1", "assert y") + "def test_b():\n    pytest.skip('later')\n"
    assert compare(old, new) == []


def test_ignore_comment_needs_a_reason_and_covers_one_test():
    old = body("assert x == 1") + "def test_b():\n    assert y == 1\n"

    def new(comment):
        return f"{comment}\n" + body("assert x") + "def test_b():\n    assert y\n"

    assert compare(old, new("# testsentry: ignore TS004 - rounding")) == ["TS004"]
    assert compare(old, new("# testsentry: ignore TS004")) == ["TS004", "TS004"]


def test_ignore_text_inside_a_string_does_not_count():
    new = body("s = '# testsentry: ignore TS004 - no'", "assert x")
    assert compare(body("assert x == 1"), new) == ["TS004"]


def test_module_comment_accepts_a_removal():
    old = body("assert x") + "def test_b():\n    assert y\n"
    new = "# testsentry: ignore TS001 - feature deleted\n\nimport os\n\n" + body("assert x")
    assert compare(old, new) == []


@pytest.mark.parametrize("old, new", [
    ("run: pytest --cov-fail-under=90", "run: pytest --cov-fail-under=50"),
    ("run: pytest --cov-fail-under=90", "run: pytest"),
])
def test_coverage_on_command_line(old, new):
    wrap = "jobs:\n  t:\n    steps:\n      - {}\n"
    assert compare_ci(wrap.format(old), wrap.format(new)) == ["TS007"]


def test_threshold_moved_between_files_is_clean():
    findings, _, _ = analyze({}, {
        "setup.cfg": ("[coverage:report]\nfail_under = 80\n", ""),
        ".coveragerc": ("", "[report]\nfail_under = 80\n"),
    })
    assert findings == []


@pytest.mark.parametrize("new", [
    "jobs:\n  t:\n    steps:\n      - run: pytest\n        continue-on-error: true\n",
    "jobs:\n  t:\n    continue-on-error: true\n    steps:\n      - run: pytest\n",
    "jobs:\n  t:\n    steps:\n      - run: |\n          pytest \\\n            -q || exit 0\n",
])
def test_test_step_that_cannot_fail(new):
    old = "jobs:\n  t:\n    steps:\n      - run: pytest\n"
    assert compare_ci(old, new) == ["TS008"]


@pytest.mark.parametrize("command", ["rm -r tmp || true", "pip install pytest || true"])
def test_non_test_commands_may_ignore_failure(command):
    assert compare_ci("", f"jobs:\n  t:\n    steps:\n      - run: {command}\n") == []


def test_makefile():
    assert compare_ci("test:\n\tpytest\n", "test:\n\tpytest || true\n", "Makefile") == ["TS008"]
