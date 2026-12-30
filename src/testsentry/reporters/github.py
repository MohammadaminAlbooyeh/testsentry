"""GitHub Actions report: annotations, job summary and one pull request comment."""
import json
import os
import sys
import urllib.error
import urllib.request

MARKER = "<!-- testsentry -->"
MAX_ROWS = 100


def _escape(value: str, prop: bool = False) -> str:
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if prop:
        value = value.replace(":", "%3A").replace(",", "%2C")
    return value


def annotation(f) -> str:
    properties = f"file={_escape(f.file, True)},title={f.rule}"
    if f.line:
        properties += f",line={f.line}"
    text = f"{f.test}: {f.message}" if f.test else f.message
    return f"::{f.severity} {properties}::{_escape(text)}"


def _cell(text: str) -> str:
    # HTML <code> keeps repository content from being read as markdown or mentions
    text = " ".join(text.split())[:300]
    for char, entity in (("&", "&amp;"), ("<", "&lt;"), (">", "&gt;"), ("|", "&#124;"),
                         ("@", "&#64;"), ("`", "&#96;"), ("[", "&#91;")):
        text = text.replace(char, entity)
    return f"<code>{text}</code>"


def _table(findings):
    rows = ["| Rule | Severity | Location | Change |", "|---|---|---|---|"]
    for f in findings[:MAX_ROWS]:
        where = f.file + (f":{f.line}" if f.line else "") + (f"::{f.test}" if f.test else "")
        rows.append(f"| {f.rule} | {f.severity} | {_cell(where)} | {_cell(f.message)} |")
    if len(findings) > MAX_ROWS:
        rows.append(f"\n{len(findings) - MAX_ROWS} more findings are in the job log.")
    return "\n".join(rows)


def markdown(findings, ignored=(), notes=()) -> str:
    lines = [MARKER, "### testsentry"]
    if findings:
        lines.append(f"{len(findings)} change(s) reduce what the tests check. "
                     "Please confirm that each one is intentional.\n")
        lines.append(_table(findings))
    else:
        lines.append("No weakened tests found.")
    if ignored:
        lines.append(f"\n<details><summary>{len(ignored)} accepted by ignore comment</summary>\n")
        lines.append(_table(ignored))
        lines.append("\n</details>")
    lines += [f"\nNote: {_cell(n)}" for n in notes]
    return "\n".join(lines) + "\n"


def _request(method, url, token, payload=None):
    request = urllib.request.Request(
        url,
        method=method,
        data=None if payload is None else json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "testsentry",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def _pull_number(env):
    try:
        with open(env["GITHUB_EVENT_PATH"], encoding="utf-8") as fh:
            return json.load(fh)["pull_request"]["number"]
    except (KeyError, OSError, ValueError, TypeError):
        return None


def post_comment(body, has_findings, env=os.environ):
    """Create or update the testsentry comment. Failure never changes the result."""
    token, repo, number = env.get("GITHUB_TOKEN"), env.get("GITHUB_REPOSITORY"), _pull_number(env)
    if not (token and repo and number):
        return
    api = f"{env.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{repo}"
    try:
        existing, page = None, 1
        while existing is None:
            comments = _request("GET", f"{api}/issues/{number}/comments?per_page=100&page={page}", token)
            existing = next((c for c in comments
                             if c.get("body", "").startswith(MARKER) and c["user"]["type"] == "Bot"), None)
            if len(comments) < 100:
                break
            page += 1
        if existing:
            _request("PATCH", f"{api}/issues/comments/{existing['id']}", token, {"body": body})
        elif has_findings:
            _request("POST", f"{api}/issues/{number}/comments", token, {"body": body})
    except (urllib.error.URLError, OSError, ValueError) as exc:
        # pull requests from forks get a read-only token
        print(f"::warning::testsentry could not comment on the pull request: {_escape(str(exc))}",
              file=sys.stderr)


def report(findings, ignored=(), notes=(), env=os.environ):
    for f in findings:
        print(annotation(f))
    body = markdown(findings, ignored, notes)
    summary = env.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(body)
    post_comment(body, bool(findings or ignored), env)
