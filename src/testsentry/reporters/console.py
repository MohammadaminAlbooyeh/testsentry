from ..models import Finding


def report(findings):
    for f in findings:
        print(f"[{f.rule}] {f.severity}: {f.file}::{f.test} - {f.message}")
    errors = [f for f in findings if f.severity == "error"]
    return 1 if errors else 0
