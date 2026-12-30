"""CLI entry point. Exit codes: 0 clean, 1 failing findings, 2 tool failure."""
import argparse
import posixpath
import sys
from fnmatch import fnmatch

from . import __version__, git
from .analyzer import AnalysisError, analyze
from .config import ConfigError, load_config
from .reporters import console, github
from .rules import ci_config


def _is_test_file(path, test_paths) -> bool:
    if not path or not path.endswith(".py"):
        return False
    name = posixpath.basename(path)
    if fnmatch(name, "test_*.py") or fnmatch(name, "*_test.py"):
        return True
    for root in test_paths:
        root = posixpath.normpath(root)
        if root == "." or path == root or path.startswith(root + "/"):
            # in "." only the naming convention above identifies tests
            return root != "."
    return False


def run(base, repo=".", use_github=False) -> int:
    root = git.repo_root(repo)
    commit = git.merge_base(root, base)
    config = load_config(git.old_version(root, commit, "pyproject.toml"),
                         git.new_version(root, "pyproject.toml"))

    tests, configs, renamed, deleted = {}, {}, {}, set()
    for change in git.changed_files(root, commit):
        old_path, new_path = change
        old_test = _is_test_file(old_path, config.test_paths)
        new_test = _is_test_file(new_path, config.test_paths)
        if old_test:
            # a test file renamed to a non-test name no longer runs
            old_src = git.old_version(root, commit, old_path)
            previous = tests.get(old_path, ("", ""))
            tests[old_path] = (old_src, previous[1])
            if new_path is None:
                deleted.add(old_path)
            elif new_test and new_path != old_path:
                renamed[old_path] = new_path
        if new_test:
            previous = tests.get(new_path, ("", ""))
            tests[new_path] = (previous[0], git.new_version(root, new_path))

        for path, side in ((old_path, 0), (new_path, 1)):
            if path and ci_config.is_config(path):
                pair = list(configs.get(path, ("", "")))
                pair[side] = (git.old_version(root, commit, path) if side == 0
                              else git.new_version(root, path))
                configs[path] = tuple(pair)

    findings, ignored, notes = analyze(tests, configs, renamed, deleted, config.ignore_rules)
    console.report(findings, ignored, notes)
    if use_github:
        github.report(findings, ignored, notes)
    failing = {"error"} if config.fail_on == "error" else {"error", "warning"}
    return 1 if any(f.severity in failing for f in findings) else 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="testsentry",
        description="Flag changes that make tests pass by making them weaker.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    check = sub.add_parser("check", help="compare the working tree with a base branch")
    check.add_argument("--base", default="origin/main", help="default: origin/main")
    check.add_argument("--repo", default=".", help="path inside the repository")
    check.add_argument("--github", action="store_true",
                       help="also write annotations, a job summary and a pull request comment")
    args = parser.parse_args(argv)
    try:
        code = run(args.base, args.repo, args.github)
    except (git.GitError, ConfigError, AnalysisError) as exc:
        print(f"testsentry: {exc}", file=sys.stderr)
        code = 2
    except Exception as exc:  # any crash must not look like "errors found"
        print(f"testsentry: internal error: {type(exc).__name__}: {exc}", file=sys.stderr)
        code = 2
    sys.exit(code)


if __name__ == "__main__":
    main()
