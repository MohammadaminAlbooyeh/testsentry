"""CLI entry point."""
import argparse
import sys
from .config import load_config
from .git import changed_test_files, old_version
from .parser import parse_file
from .matcher import match
from .analyzer import analyze
from .reporters import console


def main():
    parser = argparse.ArgumentParser(prog="testsentry")
    sub = parser.add_subparsers(dest="cmd")
    check = sub.add_parser("check")
    check.add_argument("--base", default="origin/main")
    args = parser.parse_args()
    if args.cmd != "check":
        parser.print_help()
        return 2
    cfg = load_config()
    files = cfg.get("test_paths", ["tests"])
    all_old, all_new = [], []
    old_ci = new_ci = ""
    for f in files:
        new_src = open(f).read() if __import__("os").path.exists(f) else ""
        old_src = ""
        all_new += parse_file(f, new_src)
    paired, removed, added = match(all_old, all_new)
    findings = analyze(paired, removed, added, old_ci, new_ci, cfg.get("ignore_rules", []))
    code = console.report(findings)
    sys.exit(code)


if __name__ == "__main__":
    main()
