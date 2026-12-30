"""TS007 and TS008: weaker coverage thresholds and test steps that cannot fail."""
import posixpath
import re

import yaml

from .base import finding

CONFIG_NAMES = {"pyproject.toml", ".coveragerc", "setup.cfg", "tox.ini", "pytest.ini",
                "Makefile", "noxfile.py", "action.yml", "action.yaml"}

THRESHOLD = re.compile(
    r"""(?:--cov-fail-under|--fail-under|\bfail_under)[\s=:'",]+(\d+(?:\.\d+)?)"""
)
TEST_COMMAND = re.compile(
    r"\b(?:pytest|py\.test|unittest|tox|nox|coverage\s+run)\b"
    r"|\b(?:make|just|npm(?:\s+run)?|hatch(?:\s+run)?)\s+test\b"
)
INSTALL = re.compile(r"\b(?:pip|apt|apt-get|brew|uv pip|poetry)\s+(?:install|add)\b")
NEVER_FAILS = re.compile(r"\|\|\s*(?:true\b|:(?=\s|$|['\"])|exit\s+0\b)")


def is_config(path: str) -> bool:
    name = posixpath.basename(path)
    if name in CONFIG_NAMES:
        return True
    return path.startswith(".github/") and name.endswith((".yml", ".yaml"))


def check(configs):
    """configs: {path: (old_text, new_text)}; a missing side is ''."""
    return _coverage(configs) + _ignored_failures(configs)


def _strip_comments(text: str) -> str:
    return "\n".join(re.sub(r"(^|\s)#.*$", "", line) for line in text.splitlines())


def _thresholds(text: str):
    found = []
    for number, line in enumerate(_strip_comments(text).splitlines(), 1):
        found += [(float(v), number) for v in THRESHOLD.findall(line)]
    return sorted(found, reverse=True)


def _coverage(configs):
    out = []
    values = {p: (_thresholds(old), _thresholds(new)) for p, (old, new) in configs.items()}
    # thresholds that appeared, so that moving one between files is not flagged
    gained = [v for old, new in values.values() for v, _ in new[len(old):]]
    for path, (old, new) in values.items():
        for (was, _), (now, line) in zip(old, new):
            if now < was:
                out.append(finding("TS007", path, "", f"Coverage threshold lowered: {was:g} -> {now:g}", line))
        for was, _ in old[len(new):]:
            moved = next((v for v in gained if v >= was), None)
            if moved is None:
                out.append(finding("TS007", path, "", f"Coverage threshold {was:g} removed"))
            else:
                gained.remove(moved)
    return out


def _commands(script: str):
    joined = re.sub(r"\\\r?\n\s*", " ", script)
    return [line.strip() for line in _strip_comments(joined).splitlines() if line.strip()]


def _is_test(command: str) -> bool:
    return bool(TEST_COMMAND.search(command)) and not INSTALL.search(command)


def _swallows(command: str) -> bool:
    return bool(NEVER_FAILS.search(command)) and _is_test(command)


def _enabled(value) -> bool:
    # an expression such as ${{ matrix.experimental }} may be true, so it counts
    return value not in (None, False, "false")


def _workflow_problems(text: str):
    """Problems in a workflow or composite action, as a set of descriptions."""
    data = yaml.safe_load(text) if text.strip() else None
    if not isinstance(data, dict):
        return set()
    jobs = dict(data.get("jobs") or {})
    if isinstance(data.get("runs"), dict):
        jobs["runs"] = data["runs"]
    problems = set()
    for job_name, job in jobs.items():
        if not isinstance(job, dict):
            continue
        has_test = False
        for index, step in enumerate(job.get("steps") or []):
            if not isinstance(step, dict):
                continue
            commands = _commands(str(step.get("run", "")))
            label = str(step.get("name") or step.get("id") or "")
            is_test = any(map(_is_test, commands)) or bool(re.search(r"\btests?\b", label, re.I))
            has_test = has_test or is_test
            label = label or next((c for c in commands if _is_test(c)), f"step {index + 1}")
            label = NEVER_FAILS.sub("", label).strip()
            if any(map(_swallows, commands)):
                problems.add(("|| true", f"job '{job_name}', step '{label}'"))
            if is_test and _enabled(step.get("continue-on-error")):
                problems.add(("continue-on-error", f"job '{job_name}', step '{label}'"))
        if has_test and _enabled(job.get("continue-on-error")):
            problems.add(("continue-on-error", f"job '{job_name}'"))
    return problems


def _problems(path: str, text: str):
    if path.endswith((".yml", ".yaml")):
        return _workflow_problems(text)
    return {("|| true", f"`{NEVER_FAILS.sub('', c).strip()}`") for c in _commands(text) if _swallows(c)}


def _ignored_failures(configs):
    out = []
    for path, (old, new) in configs.items():
        try:
            before = _problems(path, old)
        except yaml.YAMLError:
            before = set()
        for what, where in sorted(_problems(path, new) - before):
            out.append(finding("TS008", path, "", f"`{what}` added to {where}"))
    return out
