from ..models import Finding


def check(removed_tests):
    out = []
    for t in removed_tests:
        out.append(Finding(rule="TS001", severity="error", file=t.file, test=t.name,
                           message="Test removed"))
    return out
