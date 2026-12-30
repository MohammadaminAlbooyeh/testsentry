"""Data models for testsentry."""
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Assertion:
    kind: str
    expr: str


@dataclass
class TestCase:
    file: str
    class_name: Optional[str]
    name: str
    assertions: List[Assertion] = field(default_factory=list)
    skipped: bool = False
    skip_reason: Optional[str] = None
    xfail: bool = False


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    test: str
    message: str
