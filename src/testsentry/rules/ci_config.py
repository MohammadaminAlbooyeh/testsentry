from ..models import Finding


def check(old_ci, new_ci):
    out = []
    if "|| true" in new_ci and "|| true" not in old_ci:
        out.append(Finding(rule="TS008", severity="error", file="ci", test="", message="|| true added"))
    if "continue-on-error: true" in new_ci and "continue-on-error: true" not in old_ci:
        out.append(Finding(rule="TS008", severity="error", file="ci", test="", message="continue-on-error added"))
    return out
