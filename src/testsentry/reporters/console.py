"""Plain-text report."""


def _clean(text: str) -> str:
    """Keep repository content from injecting control codes or extra lines."""
    return "".join(c if c.isprintable() else " " for c in text)


def format_finding(f) -> str:
    where = f.file + (f":{f.line}" if f.line else "") + (f"::{f.test}" if f.test else "")
    return _clean(f"[{f.rule}] {f.severity}: {where} - {f.message}")


def report(findings, ignored=(), notes=()):
    for note in notes:
        print(_clean(f"note: {note}"))
    for f in findings:
        print(format_finding(f))
    errors = sum(f.severity == "error" for f in findings)
    summary = f"testsentry: {errors} error(s), {len(findings) - errors} warning(s)"
    if ignored:
        summary += f", {len(ignored)} ignored by comment"
    print(summary)
