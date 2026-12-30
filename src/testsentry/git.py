"""Changed files and old versions, read through the git command line."""
import subprocess
from pathlib import Path
from typing import NamedTuple, Optional


class GitError(Exception):
    pass


class Change(NamedTuple):
    old_path: Optional[str]  # None when the file is new
    new_path: Optional[str]  # None when the file was deleted


def _git(root, *args) -> bytes:
    try:
        result = subprocess.run(["git", "-C", str(root), *args], capture_output=True)
    except FileNotFoundError as exc:
        raise GitError("git is not installed") from exc
    if result.returncode:
        message = result.stderr.decode(errors="replace").strip()
        raise GitError(f"git {args[0]} failed: {message}")
    return result.stdout


def repo_root(path=".") -> Path:
    return Path(_git(path, "rev-parse", "--show-toplevel").decode().strip())


def merge_base(root, base: str) -> str:
    if base.startswith("-"):
        raise GitError(f"invalid base: {base}")
    return _git(root, "merge-base", base, "HEAD").decode().strip()


def changed_files(root, commit: str):
    """Differences between a commit and the working tree, untracked included."""
    fields = _git(root, "diff", "--name-status", "-z", "-M", "--no-ext-diff", commit, "--")
    parts = iter(fields.decode("utf-8", "surrogateescape").split("\0"))
    changes = []
    for status in parts:
        if not status:
            continue
        path = next(parts)
        if status[0] in "RC":
            new_path = next(parts)
            changes.append(Change(path if status[0] == "R" else None, new_path))
        elif status[0] == "A":
            changes.append(Change(None, path))
        elif status[0] == "D":
            changes.append(Change(path, None))
        else:
            changes.append(Change(path, path))
    untracked = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    changes += [Change(None, p) for p in untracked.decode("utf-8", "surrogateescape").split("\0") if p]
    return changes


def old_version(root, commit: str, path: str) -> str:
    """Content of a file at a commit, or '' if it did not exist."""
    if not _git(root, "ls-tree", "--name-only", commit, "--", path):
        return ""
    return _git(root, "show", f"{commit}:{path}").decode("utf-8-sig", errors="replace")


def new_version(root, path: str) -> str:
    target = Path(root) / path
    if target.is_symlink() or not target.is_file():
        return ""
    return target.read_bytes().decode("utf-8-sig", errors="replace")
