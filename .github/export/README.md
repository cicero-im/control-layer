# Public export

`doublewordai/control-layer-public` is a read-only copy of this repository's
releases. The `Export to public repository` workflow writes it; nothing else
pushes there.

On each product release (`vX.Y.Z`) the workflow:

1. Copies the paths listed in `PUBLIC_FILES` in `copy.bara.sky`, at the
   release tag, to a directory. A path that is not listed is not published.
2. Removes comments from the source files in that directory.
3. Builds the commit message from the release notes, without links to this
   repository.
4. Stops if the directory or the message matches a forbidden pattern.
5. Pushes the directory as one commit, and the release tag, to the public
   repository.

## Comments

`strip_comments.py` removes every comment, doc comments included, from Rust,
TypeScript, JavaScript, Python, shell, TOML and CSS files. It reads each file
with a parser, so a `//` in a string or in JSX text is not a comment. It then
checks that the code of the file did not change, and stops the export if it
did.

These stay:

- Comments that a tool reads: the shebang line, `eslint-disable`,
  `@ts-ignore`, `/// <reference>`, `# noqa`, `# shellcheck` and the others in
  `KEEP`.
- Comments in SQL, YAML, the Dockerfile and the justfile. sqlx checksums the
  text of a migration, and the comments in `config.yaml` are its
  documentation.
- Comment text inside a string or a here-document, for example a code sample
  that the dashboard shows.

For a note in a file that keeps its comments, mark the line:

```sql
-- INTERNAL: this note stays in this repository
```

The marker works after `//`, `#`, `--`, `<!--` and `/*`, on a line of its own.
In a file that keeps its comments, a marker anywhere else stops the export.
In a file that loses its comments, the marker goes with its comment.

Because doc comments are removed, a build from the public repository has no
crate documentation and no descriptions in its OpenAPI document.

## Configuration

| Name | Kind | Purpose |
|---|---|---|
| `PUBLIC_EXPORT_APP_ID` | Variable | GitHub App installed on the public repository with contents write. Releases are not exported while it is unset |
| `PUBLIC_EXPORT_APP_PRIVATE_KEY` | Secret | Private key of that App |
| `EXPORT_FORBIDDEN_PATTERNS` | Secret | One case-insensitive regular expression per line. The export fails when it is empty |
| `PUBLIC_EXPORT_HOLD` | Variable | `true` stops every export except a dry run |

A failed check prints the file, the line and the pattern number, not the text.

A hold stops manual runs too, except with `dry_run`. To publish after a hold,
remove the variable and run the workflow by hand with the newest release tag.
Each export replaces the public tree, so a skipped release is included in the
next one. `dry_run` runs every check, needs no App, and pushes nothing.

## Tests

```sh
python3 -B .github/export/test_public_export.py
pip install tree-sitter-language-pack==1.25.0
python3 -B .github/export/test_strip_comments.py
```
