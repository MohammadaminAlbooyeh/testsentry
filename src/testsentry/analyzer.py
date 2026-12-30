"""Run rules and apply ignores."""
from typing import List
from .models import TestCase, Finding
from .rules import base as rules_base
from .rules import removed, skipped, assertions, ci_config


def analyze(paired, removed_tests, added_tests, old_ci, new_ci, ignore_rules):
    findings: List[Finding] = []
    findings += removed.check(removed_tests)
    findings += skipped.check(paired)
    findings += assertions.check(paired)
    findings += ci_config.check(old_ci, new_ci)
    if ignore_rules:
        findings = [f for f in findings if f.rule not in ignore_rules]
    return findings
