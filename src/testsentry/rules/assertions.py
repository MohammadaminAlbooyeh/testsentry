from ..models import Finding


def check(paired):
    out = []
    for old, new in paired:
        if len(new.assertions) < len(old.assertions):
            out.append(Finding(rule="TS003", severity="warning", file=new.file, test=new.name,
                               message="Fewer assertions"))
    return out
