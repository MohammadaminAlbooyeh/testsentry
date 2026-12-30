"""TS002: skip, skipif or xfail added."""
from .base import finding


def check(paired):
    out = []
    for old, new in paired:
        added = sorted(new.markers - old.markers)
        if added:
            out.append(finding("TS002", new.file, new.qualname, f"{', '.join(added)} added", new.line))
    return out
