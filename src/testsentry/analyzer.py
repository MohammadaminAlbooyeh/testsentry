"""Run rules and apply ignore comments."""
import io
import re
import tokenize

from .matcher import match
from .parser import parse_file
from .rules import assertions, ci_config, removed, skipped

IGNORE = re.compile(r"#\s*testsentry:\s*ignore\s+(TS\d{3}(?:\s*,\s*TS\d{3})*)\s*[-:]\s*\S")


class AnalysisError(Exception):
    pass


def analyze(tests, configs, renamed=None, deleted=(), ignore_rules=()):
    """Compare both sides.

    tests and configs map a path to (old_source, new_source), '' when the file
    does not exist on that side. Returns (findings, ignored, notes).
    """
    old, new, notes = [], [], []
    for path, (old_src, new_src) in sorted(tests.items()):
        try:
            new += parse_file(path, new_src)
        except (SyntaxError, ValueError) as exc:
            raise AnalysisError(f"cannot parse {path}: {exc}") from exc
        try:
            old += parse_file(path, old_src)
        except (SyntaxError, ValueError):
            notes.append(f"{path}: the base version does not parse, so it was not compared")

    paired, gone, _ = match(old, new, renamed)
    findings = removed.check(gone, deleted)
    findings += skipped.check(paired)
    findings += assertions.check(paired)
    try:
        findings += ci_config.check(configs)
    except Exception as exc:
        raise AnalysisError(f"cannot read CI configuration: {exc}") from exc

    sources = {p: s[1] for p, s in {**configs, **tests}.items()}
    spans = {}
    for test in new:
        spans.setdefault(test.file, []).append((test.qualname, test.start, test.end))

    kept, ignored = [], []
    comments = {path: _ignore_comments(path, src) for path, src in sources.items()}
    for f in sorted(findings, key=lambda f: (f.file, f.line, f.rule, f.test)):
        if f.rule in ignore_rules:
            continue
        silenced = _silenced(f, comments.get(f.file, []), spans.get(f.file, []), sources.get(f.file, ""))
        (ignored if silenced else kept).append(f)
    return kept, ignored, notes


def _ignore_comments(path, source):
    """[(line, {rules})] for real comments that give a reason."""
    if path.endswith(".py"):
        try:
            tokens = tokenize.generate_tokens(io.StringIO(source).readline)
            lines = [(t.start[0], t.string) for t in tokens if t.type == tokenize.COMMENT]
        except (tokenize.TokenError, SyntaxError):
            return []
    else:
        lines = list(enumerate(source.splitlines(), 1))
    out = []
    for number, text in lines:
        found = IGNORE.search(text)
        if found:
            out.append((number, set(re.findall(r"TS\d{3}", found.group(1)))))
    return out


def _owner(line, spans, source_lines):
    """The test a comment belongs to: inside it, or in the comments just above."""
    for name, start, end in spans:
        if start <= line <= end:
            return name
    for name, start, _ in spans:
        if line < start and all(s.strip().startswith("#") for s in source_lines[line - 1:start - 1]):
            return name
    return None


def _silenced(finding, comments, spans, source):
    lines = source.splitlines()
    for line, rules in comments:
        if finding.rule not in rules:
            continue
        if not finding.file.endswith(".py"):
            return True
        owner = _owner(line, spans, lines)
        # removed tests have no body left: a module-level comment covers them
        if finding.rule == "TS001":
            if owner is None:
                return True
        elif owner == finding.test:
            return True
    return False
