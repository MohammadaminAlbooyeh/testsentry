# Contributing

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest
```

A rule change needs a test. A new rule also needs a before/after pair in
`tests/fixtures/<ID>/`, its severity in `src/testsentry/rules/base.py` and a row
in the README.

testsentry must never import or execute the code it analyses.

## Releasing

1. Update the version in `pyproject.toml` and `src/testsentry/__init__.py`, and
   the changelog.
2. Push a `vX.Y.Z` tag. The release workflow publishes to PyPI. It needs a
   trusted publisher configured on PyPI for the `pypi` environment.
3. Move the major tag that Action users depend on: `git tag -f v1 && git push -f origin v1`.
