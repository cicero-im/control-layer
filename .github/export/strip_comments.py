#!/usr/bin/env python3
"""Remove comments from the source files of an exported tree, in place.

    strip_comments.py <tree>

Each file is read with a real parser (tree-sitter), so text that only looks
like a comment (a URL in a string, JSX text, a regular expression) is left
alone. After the removal the file is parsed again: its code tokens must be
the same as before, or the run fails and the export stops.

Comments that a tool reads stay: see KEEP.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from tree_sitter_language_pack import get_parser

LANGUAGES = {
    ".rs": "rust",
    ".ts": "typescript",
    ".mts": "typescript",
    ".tsx": "tsx",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".py": "python",
    ".sh": "bash",
    ".toml": "toml",
    ".css": "css",
}

COMMENT_TYPES = {"comment", "line_comment", "block_comment", "html_comment"}

# Comments that change how a tool treats the code.
KEEP = re.compile(
    rb"eslint-|@ts-(?:ignore|expect-error|nocheck|check)|prettier-ignore|biome-ignore"
    rb"|istanbul ignore|(?:c8|v8) ignore|@vite-ignore|@vitest-environment|webpack[A-Z]"
    rb"|#__PURE__|@__PURE__|^///\s*<reference|@jsx|@license|@preserve"
    rb"|SPDX-License-Identifier"
    rb"|^#\s*(?:noqa|type:|pragma:|pylint:|fmt:|ruff:|mypy:|shellcheck|-\*-)"
)


class StripError(RuntimeError):
    pass


def _comments(root):
    """Top-level comment nodes, in order."""
    found, stack = [], [root]
    while stack:
        node = stack.pop()
        if node.type in COMMENT_TYPES:
            found.append(node)
        else:
            stack.extend(reversed(node.children))
    return found


def _tokens(root):
    """Every leaf outside a comment, as (type, text)."""
    found, stack = [], [root]
    while stack:
        node = stack.pop()
        if node.type in COMMENT_TYPES:
            continue
        if node.child_count == 0:
            found.append((node.type, node.text))
        else:
            stack.extend(reversed(node.children))
    return found


def _keep(source: bytes, node) -> bool:
    text = source[node.start_byte : node.end_byte]
    if node.start_byte == 0 and text.startswith(b"#!"):
        return True
    return KEEP.search(text) is not None


def _removal(source: bytes, start: int, end: int) -> tuple[int, int, bytes]:
    """The range to cut for one comment, and what to put in its place."""
    # Some grammars include the line end in a line comment.
    while end > start and source[end - 1 : end] in (b"\n", b"\r"):
        end -= 1
    line_start = source.rfind(b"\n", 0, start) + 1
    line_end = source.find(b"\n", end)
    if line_end == -1:
        line_end = len(source)
    before = source[line_start:start]
    after = source[end:line_end]
    if not before.strip() and not after.strip():
        # The comment has its lines to itself: remove the lines.
        return line_start, min(line_end + 1, len(source)), b""
    if not after.strip():
        # Trailing comment: remove it and the space before it.
        keep_carriage_return = 1 if after.endswith(b"\r") else 0
        return line_start + len(before.rstrip()), line_end - keep_carriage_return, b""
    if not before.strip():
        # Code follows on the same line: keep the indentation.
        return start, end + len(after) - len(after.lstrip(b" \t")), b""
    # Between two pieces of code: do not let them join.
    space_before = source[start - 1 : start].isspace()
    space_after = source[end : end + 1].isspace()
    if space_before and space_after:
        # One space is enough.
        return start, end + len(after) - len(after.lstrip(b" \t")), b""
    return start, end, b"" if space_before or space_after else b" "


def strip(source: bytes, language: str) -> tuple[bytes, int]:
    """Return the source without comments and the number removed."""
    parser = get_parser(language)
    tree = parser.parse(source)
    comments = _comments(tree.root_node)
    kept = [source[n.start_byte : n.end_byte] for n in comments if _keep(source, n)]
    cuts = sorted(
        _removal(source, n.start_byte, n.end_byte)
        for n in comments
        if not _keep(source, n)
    )
    if not cuts:
        return source, 0

    pieces, position = [], 0
    for start, end, replacement in cuts:
        start = max(start, position)
        if end <= start:
            continue
        pieces.append(source[position:start])
        pieces.append(replacement)
        position = end
    pieces.append(source[position:])
    result = b"".join(pieces)

    after = parser.parse(result)
    if _tokens(after.root_node) != _tokens(tree.root_node):
        raise StripError("the code changed when the comments were removed")
    if after.root_node.has_error and not tree.root_node.has_error:
        raise StripError("the file no longer parses")
    remaining = [result[n.start_byte : n.end_byte] for n in _comments(after.root_node)]
    if [c.rstrip() for c in remaining] != [c.rstrip() for c in kept]:
        raise StripError("a comment is still there")
    return result, len(cuts)


def strip_tree(tree: Path) -> tuple[int, int, list[str]]:
    files = removed = 0
    failures = []
    for path in sorted(tree.rglob("*")):
        language = LANGUAGES.get(path.suffix)
        if language is None or not path.is_file() or path.is_symlink():
            continue
        if ".git" in path.relative_to(tree).parts:
            continue
        try:
            result, count = strip(path.read_bytes(), language)
        except StripError as error:
            failures.append(f"{path.relative_to(tree)}: {error}")
            continue
        if count:
            path.write_bytes(result)
            files += 1
            removed += count
    return files, removed, failures


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    if not Path(argv[1]).is_dir():
        print(f"{argv[1]} is not a directory", file=sys.stderr)
        return 1
    files, removed, failures = strip_tree(Path(argv[1]))
    for failure in failures:
        print(failure, file=sys.stderr)
    if failures:
        print(f"{len(failures)} file(s) failed: nothing published", file=sys.stderr)
        return 1
    print(f"Removed {removed} comments from {files} files")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
