import pytest

from testsentry.parser import parse_file


def parse(source):
    return {t.qualname: t for t in parse_file("test_x.py", source)}


def test_collects_functions_methods_and_nested_classes_once():
    tests = parse(
        "def test_a(): pass\n"
        "def helper(): pass\n"
        "class TestB:\n"
        "    async def test_c(self): pass\n"
        "    class TestD:\n"
        "        def test_e(self): pass\n"
    )
    assert sorted(tests) == ["TestB::TestD::test_e", "TestB::test_c", "test_a"]


@pytest.mark.parametrize("source, marker", [
    ("@pytest.mark.skipif(True, reason='r')\ndef test_a(): pass", "skipif"),
    ("@pytest.mark.xfail\ndef test_a(): pass", "xfail"),
    ("def test_a():\n    pytest.skip('r')", "skip"),
    ("def test_a():\n    raise unittest.SkipTest('r')", "skip"),
    ("pytestmark = pytest.mark.skip\ndef test_a(): pass", "skip"),
    ("pytest.importorskip('numpy')\ndef test_a(): pass", "skipif"),
])
def test_skip_forms(source, marker):
    assert parse(source)["test_a"].markers == {marker}


def test_class_decorator_applies_to_methods():
    tests = parse("@unittest.skip('r')\nclass TestA:\n    def test_b(self): pass\n")
    assert tests["TestA::test_b"].markers == {"skip"}


def test_unrelated_skip_method_is_not_a_marker():
    assert parse("def test_a():\n    reader.skip(3)\n")["test_a"].markers == set()


def test_counts_every_assertion_style():
    test = parse(
        "def test_a(self):\n"
        "    assert a == 1 and b == 2\n"
        "    self.assertEqual(c, 3)\n"
        "    mock.assert_called_once_with(4)\n"
        "    with pytest.raises(KeyError):\n"
        "        d()\n"
    )["test_a"]
    assert [a.kind for a in test.assertions] == ["assert", "assert", "assert", "mock", "raises"]
