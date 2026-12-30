# testsentry

Flag pull requests that make tests pass by making them weaker.

A green CI run does not mean the code is correct if a test was deleted, skipped
or loosened to get there. `testsentry` compares the Python tests on the base
branch and on the pull request and lists every change it recognises as reducing
what they check. It never runs your code; it only parses it.

## Usage

```bash
pip install testsentry
testsentry check --base origin/main
```

The working tree, including uncommitted and untracked files, is compared with
the merge base of `--base` and `HEAD`.

Exit codes: `0` clean, `1` errors found, `2` tool failure.

```
[TS001] error: tests/test_cart.py::test_empty - Test removed
[TS004] error: tests/test_cart.py:8::test_total - Weaker assertion: `assert total() == 42` became `assert total() is not None`
testsentry: 2 error(s), 0 warning(s)
```

## GitHub Action

```yaml
name: testsentry
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - uses: MohammadaminAlbooyeh/testsentry@v1
```

Findings appear as annotations, in the job summary and in one pull request
comment that is updated on each push. Pull requests from forks get a read-only
token, so they get annotations and the summary but no comment.

A pull request can edit the workflow that runs this check. To stop that from
going unnoticed, make the check required in your branch rules and review changes
to `.github/`.

| Input | Default |
|-------|---------|
| `base` | the pull request's base branch |
| `github-token` | `${{ github.token }}` |
| `python-version` | `3.12` |

## Rules

| ID | Detects | Severity |
|----|---------|----------|
| TS001 | Test function or file removed | error |
| TS002 | `skip`, `skipif` or `xfail` added | error |
| TS003 | Fewer assertions in a test | warning |
| TS004 | Weaker assertion, e.g. `== 42` becomes `is not None` | error |
| TS005 | `pytest.raises` widened to `Exception` | warning |
| TS006 | Larger tolerance in `pytest.approx` or `assertAlmostEqual` | warning |
| TS007 | Coverage threshold lowered or removed | error |
| TS008 | `\|\| true` or `continue-on-error` added to a test step | error |

## Configuration (`pyproject.toml`)

```toml
[tool.testsentry]
test_paths = ["tests"]   # files named test_*.py or *_test.py always count
ignore_rules = []        # e.g. ["TS003"]
fail_on = "error"        # or "warning"
```

`ignore_rules` and `fail_on` are read from the **base** branch, so a pull request
cannot switch off its own checks. A change to them takes effect once merged.

## Accepting an intentional change

```python
# testsentry: ignore TS002 - waiting for the upstream fix
@pytest.mark.skip
def test_upload():
    ...
```

- A reason is required.
- Put the comment inside the test or directly above it.
- For a removed test (TS001), put it anywhere in that file outside a test.
- In CI and config files, the comment applies to the whole file.
- A deleted test file has no place for a comment. Keep the file with the comment,
  or merge after a human has reviewed the failure.

Accepted findings are still listed in the pull request comment.

## Limitations

- Python only (pytest and unittest).
- A removed or changed test can be legitimate; the tool asks for a human decision.
- It cannot detect weakening through changed mocks or fixtures.
- Removed `parametrize` cases, early `return`s and `try`/`except` around an
  assertion are not detected.
- Assertions are compared by the expression they check. Renaming a variable can
  hide a weaker assertion from TS004.
- Moving assertions into a helper whose name does not start with `assert` is
  reported as fewer assertions.
- Renamed and rewritten tests may be reported as removed.

## Roadmap

- v0.1: the rules above, CLI, Action
- v0.2: mock and fixture analysis
- v0.3: JavaScript and TypeScript tests
