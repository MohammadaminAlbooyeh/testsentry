"""TS003 to TS006: fewer or weaker assertions."""
from collections import Counter

from .base import finding

BROAD = {"Exception", "BaseException"}
DEFAULT_REL, DEFAULT_ABS = 1e-6, 1e-12


def check(paired):
    out = []
    for old, new in paired:
        def add(rule, message, line=new.line):
            out.append(finding(rule, new.file, new.qualname, message, line))

        before, after = len(old.assertions), len(new.assertions)
        if after < before:
            add("TS003", f"Fewer assertions: {before} -> {after}")

        old_left, new_left = _changed(old.assertions, new.assertions)
        for was, now in _weakened(old_left, new_left):
            add("TS004", f"Weaker assertion: `{was.expr}` became `{now.expr}`", now.line)
        for was, now in _widened(old.assertions, new.assertions):
            add("TS005", f"Expected exception widened: {', '.join(was.exceptions)} -> "
                         f"{', '.join(now.exceptions)}", now.line)
        for was, now in _loosened(old_left, new_left):
            add("TS006", f"Larger tolerance: `{was.expr}` became `{now.expr}`", now.line)
    return out


def _changed(old, new):
    """Drop assertions that are textually identical on both sides."""
    def subtract(items, other):
        budget = Counter(a.expr for a in other)
        left = []
        for a in items:
            if budget[a.expr]:
                budget[a.expr] -= 1
            else:
                left.append(a)
        return left

    return subtract(old, new), subtract(new, old)


def _by_subject(old, new, key):
    """Pair assertions about the same subject, strictest first."""
    groups = {}
    for side, items in enumerate((old, new)):
        for a in items:
            if key(a):
                groups.setdefault((a.kind, a.subject), ([], []))[side].append(a)
    for before, after in groups.values():
        before.sort(key=lambda a: -a.strength)
        after.sort(key=lambda a: -a.strength)
        yield from zip(before, after)


def _weakened(old, new):
    usable = lambda a: a.kind != "raises" and a.subject
    pairs = list(_by_subject(old, new, usable))
    weaker = [(was, now) for was, now in pairs if now.strength < was.strength]
    # `assert True` has no subject: it replaces whichever check disappeared.
    paired_old = {id(was) for was, _ in pairs}
    lost = [a for a in old if id(a) not in paired_old and a.strength > 0]
    weaker += list(zip(lost, [a for a in new if a.strength == 0]))
    return weaker


def _widened(old, new):
    """pytest.raises / assertRaises that now accept Exception."""
    old_raises = [a for a in old if a.kind == "raises"]
    new_raises = [a for a in new if a.kind == "raises"]
    broad = lambda a: bool(BROAD & set(a.exceptions))
    extra = sum(map(broad, new_raises)) - sum(map(broad, old_raises))
    if extra <= 0:
        return []
    kept = Counter(a.exceptions for a in new_raises)
    lost = []
    for a in old_raises:
        if kept[a.exceptions]:
            kept[a.exceptions] -= 1
        elif not broad(a):
            lost.append(a)
    return list(zip(lost, [a for a in new_raises if broad(a)]))[:extra]


def _is_looser(was, now) -> bool:
    if now is None:
        return False
    if was is None:  # exact comparison became approximate
        return True
    if was[0] != now[0]:
        return False
    if now[0] == "almost":
        return now[1] > was[1] * 1.000001
    _, old_rel, old_abs = was
    _, new_rel, new_abs = now
    if old_rel is None:
        old_rel = DEFAULT_REL if old_abs is None else 0
    if old_abs is None:
        old_abs = DEFAULT_ABS
    rel_grew = new_rel is not None and new_rel > max(old_rel, DEFAULT_REL if was[1] is None else 0)
    abs_grew = new_abs is not None and new_abs > old_abs
    return rel_grew or abs_grew


def _loosened(old, new):
    usable = lambda a: a.kind == "assert" and a.subject
    return [(was, now) for was, now in _by_subject(old, new, usable)
            if _is_looser(was.tolerance, now.tolerance)]
