#!/usr/bin/env python3
"""Helpers for the public export: the commit message and the forbidden check.

    public_export.py message <tag> < release-notes.md > message.txt
    public_export.py check <tree> <message.txt>

`check` reads one regular expression per line from EXPORT_FORBIDDEN_PATTERNS
and fails when the tree or the message matches one. It reports the location
and the pattern number only: the workflow log must not repeat the match.
"""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# A marker that the export did not remove. The marker is upper case: a host
# name such as "cluster.internal:8000" is not one.
BUILT_IN_PATTERNS = (r"\bINTERNAL:",)

_REPOSITORY = r"https://github\.com/doublewordai/control-layer(?![\w-])"
_VERSION_HEADING = re.compile(rf"^#+ \[([^\]]+)\]\({_REPOSITORY}/compare/[^)]*\)")
# "([#12](url))" and "([abc1234](url))": a reference with no other meaning.
_PRIVATE_REFERENCE = re.compile(rf"\s*\(\[[^\]]*\]\({_REPOSITORY}[^)]*\)\)")
# "[text](url)": keep the text.
_PRIVATE_LINK = re.compile(rf"\[([^\]]*)\]\({_REPOSITORY}[^)]*\)")
# A bare URL, with the "in" before it ("Add X by @user in <url>").
_PRIVATE_URL = re.compile(rf"(?:\s+in)?\s*{_REPOSITORY}[^\s)>\]]*")


def release_message(tag: str, notes: str) -> str:
    """Turn release notes into a commit message with no private links."""
    lines = []
    for line in notes.replace("\r\n", "\n").split("\n"):
        line = _VERSION_HEADING.sub(r"\1", line)
        line = _PRIVATE_REFERENCE.sub("", line)
        line = _PRIVATE_LINK.sub(r"\1", line)
        had_url = _PRIVATE_URL.search(line) is not None
        line = _PRIVATE_URL.sub("", line)
        if had_url and line.rstrip().endswith(":"):
            # "**Full Changelog**: <url>" says nothing without its URL.
            continue
        # A leading '#' would be dropped by git as a comment.
        line = re.sub(r"^#+ ", "", line)
        lines.append(line.rstrip())
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return f"Release {tag}\n\n{body}\n" if body else f"Release {tag}\n"


def load_patterns(configured: str) -> list[re.Pattern[str]]:
    custom = [line.strip() for line in configured.splitlines() if line.strip()]
    if not custom:
        raise SystemExit(
            "EXPORT_FORBIDDEN_PATTERNS is empty: refusing to publish unchecked"
        )
    return [
        *(re.compile(p) for p in BUILT_IN_PATTERNS),
        *(re.compile(p, re.IGNORECASE) for p in custom),
    ]


def find_matches(
    tree: Path, message: Path, patterns: list[re.Pattern[str]]
) -> list[str]:
    found = []
    files = [p for p in sorted(tree.rglob("*")) if p.is_file() and ".git" not in p.parts]
    for path in [*files, message]:
        name = "commit message" if path == message else str(path.relative_to(tree))
        for number, pattern in enumerate(patterns, start=1):
            if pattern.search(name):
                found.append(f"{name}: path matches pattern {number}")
        # Read every file: a binary file can also hold a forbidden word.
        text = path.read_bytes().decode("utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for number, pattern in enumerate(patterns, start=1):
                if pattern.search(line):
                    found.append(f"{name}:{line_number}: matches pattern {number}")
    return found


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "message":
        sys.stdout.write(release_message(argv[2], sys.stdin.read()))
        return 0
    if len(argv) == 4 and argv[1] == "check":
        patterns = load_patterns(os.environ.get("EXPORT_FORBIDDEN_PATTERNS", ""))
        found = find_matches(Path(argv[2]), Path(argv[3]), patterns)
        for entry in found:
            print(entry, file=sys.stderr)
        if found:
            print(f"{len(found)} forbidden match(es): nothing published", file=sys.stderr)
            return 1
        print(f"No forbidden match in {argv[2]} ({len(patterns)} patterns)")
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
