"""Data models for testsentry."""
from dataclasses import dataclass, field
from typing import List, Optional, Set, Tuple


@dataclass
class Assertion:
    kind: str  # "assert", "mock" or "raises"
    expr: str  # normalised source, used to spot unchanged assertions
    subject: str = ""  # what is being checked
    strength: float = 0.0  # higher means stricter; 0 can never fail
    line: int = 0
    # ("approx", rel, abs) or ("almost", delta); None for exact comparisons
    tolerance: Optional[Tuple] = None
    exceptions: Tuple[str, ...] = ()


@dataclass
class TestCase:
    file: str
    class_name: Optional[str]
    name: str
    assertions: List[Assertion] = field(default_factory=list)
    markers: Set[str] = field(default_factory=set)  # "skip", "skipif", "xfail"
    line: int = 0
    start: int = 0  # first line including decorators
    end: int = 0
    fingerprint: str = ""  # body without the name, to detect renames

    @property
    def qualname(self) -> str:
        return f"{self.class_name}::{self.name}" if self.class_name else self.name


@dataclass
class Finding:
    rule: str
    severity: str
    file: str
    test: str
    message: str
    line: int = 0
