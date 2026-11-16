#!/usr/bin/env python3
"""Needs tree-sitter-language-pack; the export workflow installs it."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from strip_comments import strip, strip_tree  # noqa: E402


class StripTest(unittest.TestCase):
    def check(self, language, source, expected, count):
        result, removed = strip(source.encode(), language)
        self.assertEqual(result.decode(), expected)
        self.assertEqual(removed, count)

    def test_rust_comments_and_doc_comments(self):
        self.check(
            "rust",
            "//! Crate docs\n"
            "/// Item docs\n"
            "#[derive(Debug)]\n"
            "pub struct A; // trailing\n"
            "fn f() {\n"
            "    /* block\n"
            "       comment */\n"
            '    let url = "http://example.com"; /* a */ let b = 1;\n'
            "}\n",
            "#[derive(Debug)]\n"
            "pub struct A;\n"
            "fn f() {\n"
            '    let url = "http://example.com"; let b = 1;\n'
            "}\n",
            5,
        )

    def test_typescript_keeps_tool_directives_and_strings(self):
        self.check(
            "tsx",
            "// a note\n"
            "// eslint-disable-next-line no-console\n"
            "console.log(`# not a comment // nor this`);\n"
            "const x = <a href=\"https://example.com\">{/* gone */}text // kept</a>;\n",
            "// eslint-disable-next-line no-console\n"
            "console.log(`# not a comment // nor this`);\n"
            "const x = <a href=\"https://example.com\">{ }text // kept</a>;\n",
            2,
        )

    def test_shell_keeps_the_shebang(self):
        self.check(
            "bash",
            "#!/usr/bin/env bash\n# a note\necho '# text' # trailing\n",
            "#!/usr/bin/env bash\necho '# text'\n",
            2,
        )

    def test_python_and_toml(self):
        self.check("python", "x = 1  # note\n# note\ny = '#'  # noqa: E501\n", "x = 1\ny = '#'  # noqa: E501\n", 2)
        self.check("toml", "# note\n[a]\nb = \"#\" # note\n", "[a]\nb = \"#\"\n", 2)

    def test_inline_comment_does_not_join_tokens(self):
        self.check("rust", "fn f() { let/**/x = 1; }\n", "fn f() { let x = 1; }\n", 1)

    def test_tree_changes_only_known_languages(self):
        with tempfile.TemporaryDirectory() as directory:
            tree = Path(directory)
            (tree / "a.rs").write_text("// note\nfn f() {}\n")
            (tree / "m.sql").write_text("-- no-transaction\nSELECT 1; -- note\n")
            (tree / "config.yaml").write_text("# docs\nport: 1\n")
            self.assertEqual(strip_tree(tree), (1, 1, []))
            self.assertEqual((tree / "a.rs").read_text(), "fn f() {}\n")
            self.assertEqual((tree / "m.sql").read_text(), "-- no-transaction\nSELECT 1; -- note\n")
            self.assertEqual((tree / "config.yaml").read_text(), "# docs\nport: 1\n")


if __name__ == "__main__":
    unittest.main()
