"""Pair old and new tests, detecting moves and renames."""
from typing import Callable, Dict, List, Tuple

from .models import TestCase

Pairs = List[Tuple[TestCase, TestCase]]


def match(old: List[TestCase], new: List[TestCase], renamed_files: Dict[str, str] = None):
    """Return (paired, removed, added).

    Tests are matched by file, class and name (following file renames), then
    moved tests by class, name and an unchanged body, then moved or renamed
    tests by body alone, and last by class and name alone.
    """
    renamed_files = renamed_files or {}
    paired: Pairs = []
    old, new = list(old), list(new)

    def pair_by(old_key: Callable, new_key: Callable):
        candidates: Dict[object, List[TestCase]] = {}
        for test in new:
            candidates.setdefault(new_key(test), []).append(test)
        for test in list(old):
            key = old_key(test)
            if key is not None and candidates.get(key):
                partner = candidates[key].pop(0)
                paired.append((test, partner))
                old.remove(test)
                new.remove(partner)

    pair_by(
        lambda t: (renamed_files.get(t.file, t.file), t.class_name, t.name),
        lambda t: (t.file, t.class_name, t.name),
    )

    def same(t):
        return (t.class_name, t.name, t.fingerprint) if t.fingerprint else None

    pair_by(same, same)
    pair_by(lambda t: t.fingerprint or None, lambda t: t.fingerprint or None)
    pair_by(lambda t: (t.class_name, t.name), lambda t: (t.class_name, t.name))
    return paired, old, new
