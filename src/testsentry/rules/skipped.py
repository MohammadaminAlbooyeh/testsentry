from ..models import Finding


def check(paired):
    out = []
    for old, new in paired:
        if new.skipped and not old.skipped:
            out.append(Finding(rule="TS002", severity="error", file=new.file, test=new.name,
                               message="skip/xfail added"))
        if new.xfail and not old.xfail:
            out.append(Finding(rule="TS002", severity="error", file=new.file, test=new.name,
                               message="xfail added"))
    return out
