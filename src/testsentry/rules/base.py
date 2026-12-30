"""Base rule helpers."""
def finding(rule, severity, file, test, message):
    from ..models import Finding
    return Finding(rule=rule, severity=severity, file=file, test=test, message=message)
