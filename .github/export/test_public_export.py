#!/usr/bin/env python3
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from public_export import find_matches, load_patterns, release_message  # noqa: E402

NOTES = (
    "## [1.2.3](https://github.com/doublewordai/control-layer/compare/v1.2.2...v1.2.3) (2026-01-02)\n"
    "\n\n### Bug Fixes\n\n"
    "* **api:** fix a thing ([#12](https://github.com/doublewordai/control-layer/issues/12))"
    " ([abc1234](https://github.com/doublewordai/control-layer/commit/abc1234def))\n"
)


class ReleaseMessageTest(unittest.TestCase):
    def test_removes_private_links_and_heading_marks(self):
        self.assertEqual(
            release_message("v1.2.3", NOTES),
            "Release v1.2.3\n\n1.2.3 (2026-01-02)\n\nBug Fixes\n\n* **api:** fix a thing\n",
        )

    def test_removes_every_link_to_this_repository(self):
        notes = (
            "* see [the guide](https://github.com/doublewordai/control-layer/blob/main/docs/a.md) first\n"
            "* raw https://github.com/doublewordai/control-layer/tree/main/dwctl here\n"
            "* Add a thing by @someone in https://github.com/doublewordai/control-layer/pull/7\n"
            "* keep https://github.com/doublewordai/control-layer-public/issues/1\n"
            "**Full Changelog**: https://github.com/doublewordai/control-layer/compare/v1...v2\n"
        )
        self.assertEqual(
            release_message("v2", notes),
            "Release v2\n\n* see the guide first\n* raw here\n"
            "* Add a thing by @someone\n"
            "* keep https://github.com/doublewordai/control-layer-public/issues/1\n",
        )

    def test_empty_notes(self):
        self.assertEqual(release_message("v1.2.3", ""), "Release v1.2.3\n")


class ForbiddenCheckTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.tree = self.root / "tree"
        (self.tree / "src").mkdir(parents=True)
        self.message = self.root / "message.txt"
        self.message.write_text("Release v1.2.3\n")

    def test_empty_pattern_list_stops_the_export(self):
        with self.assertRaises(SystemExit):
            load_patterns(" \n")

    def test_clean_tree_passes(self):
        (self.tree / "src/lib.rs").write_text("fn main() {}\n")
        self.assertEqual(find_matches(self.tree, self.message, load_patterns("acme")), [])

    def test_reports_location_without_the_match(self):
        (self.tree / "src/lib.rs").write_text("ok\n// for Acme Corp\nlet x = 1; // INTERNAL: y\n")
        (self.tree / "src/data.bin").write_bytes(b"\xff\xfe\x00acme")
        (self.tree / "src/hosts.json").write_text('{"url": "http://cluster.internal:8000"}\n')
        self.message.write_text("Release v1.2.3\n\n* fix for ACME\n")
        found = find_matches(self.tree, self.message, load_patterns("acme"))
        self.assertEqual(
            found,
            [
                "src/data.bin:1: matches pattern 2",
                "src/lib.rs:2: matches pattern 2",
                "src/lib.rs:3: matches pattern 1",
                "commit message:3: matches pattern 2",
            ],
        )
        self.assertFalse(any(re.search("acme", entry, re.I) for entry in found))

    def test_checks_file_names(self):
        (self.tree / "src/acme.rs").write_text("\n")
        found = find_matches(self.tree, self.message, load_patterns("acme"))
        self.assertEqual(found, ["src/acme.rs: path matches pattern 2"])


if __name__ == "__main__":
    unittest.main()
