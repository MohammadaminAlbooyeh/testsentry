from testsentry.matcher import match
from testsentry.parser import parse_file


def parse(path, source):
    return parse_file(path, source)


BODY = "(): assert f() == 1\n"


def test_follows_file_rename():
    old = parse("tests/test_a.py", "def test_x" + BODY)
    new = parse("tests/test_b.py", "def test_x(): assert f() == 2\n")
    paired, removed, added = match(old, new, {"tests/test_a.py": "tests/test_b.py"})
    assert (len(paired), removed, added) == (1, [], [])


def test_pairs_renamed_function_with_same_body():
    paired, removed, _ = match(parse("t.py", "def test_x" + BODY),
                               parse("t.py", "def test_y" + BODY))
    assert [(o.name, n.name) for o, n in paired] == [("test_x", "test_y")]
    assert removed == []


def test_rewritten_and_renamed_is_removed():
    _, removed, added = match(parse("t.py", "def test_x" + BODY),
                              parse("t.py", "def test_y(): assert g()\n"))
    assert [t.name for t in removed] == ["test_x"]
    assert [t.name for t in added] == ["test_y"]


def test_empty_bodies_are_not_treated_as_renames():
    _, removed, _ = match(parse("t.py", "def test_x(): pass\n"),
                          parse("t.py", "def test_y(): pass\n"))
    assert len(removed) == 1
