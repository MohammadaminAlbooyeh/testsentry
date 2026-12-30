import subprocess

import pytest

from testsentry import cli
from testsentry.models import Finding
from testsentry.reporters import github

TWO = "def test_a():\n    assert f() == 1\n\n\ndef test_b():\n    assert f() == 2\n"


@pytest.fixture
def repo(tmp_path):
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t",
                        "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)

    def write(path, text):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit():
        git("add", "-A")
        git("commit", "-qm", "c")

    git("init", "-q")
    write("tests/test_a.py", TWO)
    commit()
    git("branch", "base")
    git("checkout", "-qb", "pr")
    repo.write, repo.commit, repo.git, repo.path = write, commit, git, tmp_path
    return repo


def check(repo, base="base"):
    with pytest.raises(SystemExit) as exit_info:
        cli.main(["check", "--base", base, "--repo", str(repo.path)])
    return exit_info.value.code


def test_clean(repo, capsys):
    assert check(repo) == 0
    assert "0 error(s)" in capsys.readouterr().out


def test_deleted_file(repo, capsys):
    (repo.path / "tests/test_a.py").unlink()
    repo.commit()
    assert check(repo) == 1
    assert "Test file removed with 2 test(s)" in capsys.readouterr().out


def test_renamed_and_split_files_are_clean(repo):
    repo.git("mv", "tests/test_a.py", "tests/test_b.py")
    repo.commit()
    assert check(repo) == 0
    first, second = TWO.split("\n\n\n")
    repo.write("tests/test_b.py", first + "\n")
    repo.write("tests/test_c.py", second)  # left untracked on purpose
    assert check(repo) == 0


def test_renamed_out_of_the_test_suite(repo):
    repo.git("mv", "tests/test_a.py", "disabled.py")
    repo.commit()
    assert check(repo) == 1


def test_pull_request_cannot_silence_itself(repo):
    repo.write("pyproject.toml", '[tool.testsentry]\nignore_rules = ["TS001"]\n')
    repo.write("tests/test_a.py", TWO.split("\n\n\n")[0])
    repo.commit()
    assert check(repo) == 1


@pytest.mark.parametrize("broken", ["base", "source"])
def test_tool_failures_exit_2(repo, broken):
    if broken == "base":
        assert check(repo, "no-such-ref") == 2
    else:
        repo.write("tests/test_a.py", "def test_a(:\n")
        assert check(repo) == 2


def test_github_output_escapes_repository_content():
    finding = Finding("TS004", "error", "a,b.py", "test_a", "x\n::stop @someone |", 3)
    assert github.annotation(finding) == (
        "::error file=a%2Cb.py,title=TS004,line=3::test_a: x%0A::stop @someone |")
    body = github.markdown([finding])
    assert "@someone" not in body and "&#124;" in body
