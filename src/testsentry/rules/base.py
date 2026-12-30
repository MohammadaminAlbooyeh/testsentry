"""Rule metadata and the finding constructor shared by all rules."""
from ..models import Finding

SEVERITY = {
    "TS001": "error",
    "TS002": "error",
    "TS003": "warning",
    "TS004": "error",
    "TS005": "warning",
    "TS006": "warning",
    "TS007": "error",
    "TS008": "error",
}


def finding(rule: str, file: str, test: str, message: str, line: int = 0) -> Finding:
    return Finding(rule, SEVERITY[rule], file, test, message, line)
