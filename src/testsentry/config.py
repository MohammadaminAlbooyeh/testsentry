"""[tool.testsentry] settings from pyproject.toml."""
from dataclasses import dataclass
from typing import Tuple

try:
    import tomllib
except ImportError:  # Python < 3.11
    import tomli as tomllib

FAIL_ON = ("error", "warning")


class ConfigError(Exception):
    pass


@dataclass
class Config:
    test_paths: Tuple[str, ...] = ("tests",)
    ignore_rules: Tuple[str, ...] = ()
    fail_on: str = "error"


def _section(text: str) -> dict:
    try:
        return tomllib.loads(text).get("tool", {}).get("testsentry", {})
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"invalid pyproject.toml: {exc}") from exc


def _strings(data, key, default):
    value = data.get(key, list(default))
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{key} must be a list of strings")
    return tuple(value)


def load_config(base_text: str, head_text: str) -> Config:
    """Settings that silence findings come from the base branch only, so a pull
    request cannot switch off its own checks. test_paths is the union of both."""
    base, head = _section(base_text), _section(head_text)
    paths = _strings(base, "test_paths", Config.test_paths) + _strings(head, "test_paths", ())
    fail_on = base.get("fail_on", "error")
    if fail_on not in FAIL_ON:
        raise ConfigError(f"fail_on must be one of {', '.join(FAIL_ON)}")
    return Config(
        test_paths=tuple(dict.fromkeys(paths)),
        ignore_rules=_strings(base, "ignore_rules", ()),
        fail_on=fail_on,
    )
