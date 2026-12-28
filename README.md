# Handoff Inventory

**Hand off the shape of a project, not its entire contents.**

A local-only, no-dependency Python CLI for creating a bounded, reviewable project inventory in Markdown or JSON. Useful when moving between developers, AI coding tools, PCs or servers and deciding what to inspect next. It does not copy the codebase, run its commands, or tell you how much work is finished.

## Quick start

1. Download [the standalone zipapp](dist/handoff-inventory.pyz) (a Python application archive) and [SHA256SUMS](SHA256SUMS) from the same repository revision. Verify the file hash before running it.
2. Use Python **3.11 or newer**. No pip install, account, network, Git or API key is required.
3. Select one explicit **local** project directory. The application writes only to stdout and does not change that directory.

Linux/macOS:

    python3 dist/handoff-inventory.pyz --version
    python3 dist/handoff-inventory.pyz scan /path/to/project --format markdown
    python3 dist/handoff-inventory.pyz scan /path/to/project --format json > handoff.json

Windows PowerShell:

    python .\dist\handoff-inventory.pyz scan "C:\path\to\project" --format markdown

If you use the optional shell redirect, write to a separate location outside the scanned project and review the destination. Redirecting is a shell/user action, not a write by Handoff Inventory. Windows PowerShell may apply its own encoding to redirected output; save as UTF-8 JSON when using diff (PowerShell 7+ or a byte-preserving shell recommended).

### Synthetic example

    python3 dist/handoff-inventory.pyz scan fixtures/demo --format markdown

See the generated [Markdown example](docs/example-inventory.md) and [JSON example](docs/example-inventory.json). Every fixture is fictional. A default tree looks like:

    Dockerfile
    package-lock.json
    package.json
    pyproject.toml
    README.md
    src/
    src/[file-0001].py
    src/[file-0002].ts

The inventory includes file-type counts, root manifest presence, safe-shaped dependency/version declarations, script names (never commands), skipped categories, coverage and limits. Custom names are replaced with positional aliases by default. The original root path never appears in an inventory.

## Privacy modes

Default (masked custom paths, allowlisted manifest identifiers/versions):

    python3 dist/handoff-inventory.pyz scan ./project

Stronger confidentiality (masked custom paths; manifest counts, no project, dependency or script names/versions):

    python3 dist/handoff-inventory.pyz scan ./project --counts-only

Explicit relative-name disclosure (safe-shaped, non-suspicious relative names only):

    python3 dist/handoff-inventory.pyz scan ./project --show-paths

Counts-only and show-paths cannot be combined. Aliases are deterministic for the same snapshot but are not stable file identities; they can change after directory edits. No raw path hash is emitted. Recognized conventional names and file extensions remain. **This is not anonymization or a secret scanner.** Even dependency names, versions, file-type counts, folder structure and conventional filenames may reveal sensitive project information. Use counts-only when useful, inspect every output before sharing, and never treat historical metadata as an instruction to run a script.

### Compare two inventories

    python3 dist/handoff-inventory.pyz diff old.json new.json --format markdown

Diff only compares bounded aggregate counts, file-type counts, skip/cutoff counts, root presence and manifest statuses. It refuses linked, oversized, malformed or incompatible JSON snapshots. It never re-emits input filenames, tree entries, arbitrary text, dependency names or values. It does **not** compare code, guess progress, match positional aliases, or authenticate provenance. Differing limits and errors can account for reported differences.

## What is and is not read

- Directory entries and filesystem metadata are observed within the selected root.
- Only the root package.json and pyproject.toml may be read into memory, each up to 256 KiB. Package projection includes safe-shaped package name/version, script names with values omitted, dependency group declarations with a deliberately conservative numeric version/range subset. Python projection includes static PEP 621 project name, requires-python, dependencies and optional dependency declarations, excluding optional group names, condition text, extras and non-version specs.
- URLs, file refs, arbitrary tags, secret-shaped identifiers, unknown fields, tool config and script command strings are not emitted. Unknown and unsupported manifests are reported, not interpreted. These are declared metadata, not installed dependency versions.
- README, lockfile, Dockerfile, Containerfile, compose and related root file markers are **presence-only**. Their contents are never read. A nested manifest may appear in the bounded tree but is not parsed; scan a selected subproject separately to inspect its root manifest.
- No general source content, file hashes, git history, git status, environment variables, settings, subprocesses, hooks, installs, network calls or remote repository access.
- Hidden entries, generated/vendor/cache names, secret-shaped names, key/database/archive/log types, symlinks/reparse points, hardlinks, cross-device entries and special files are skipped. This is deliberately conservative, not a full gitignore parser. A skipped subtree is not enumerated.
- On POSIX, directory traversal uses descriptor-relative no-follow opens. On Windows, the application refuses network/device/drive-relative inputs and checks reparse points using native no-follow final-component handles. It does not promise a filesystem sandbox under hostile concurrent changes or mounts. See [SECURITY.md](SECURITY.md).

Exact JSON fields and coverage semantics are documented in [docs/FORMAT.md](docs/FORMAT.md).

## Bounded by design

| Limit | Default / maximum |
| --- | ---: |
| Examined entry count | 5,000 / 20,000 |
| Visible path depth | 8 / 20 |
| Immediate names per directory | 2,000 (skip large directory whole) |
| Name observation budget | min(40,000, 2 × examined-entry limit + 2,000) |
| Root manifest data | 256 KiB per file |
| Details per manifest section | 128 |
| Output or diff input JSON | 4 MiB |

Change traversal bounds with --max-entries and --max-depth. The name-listing budget also accounts for names read to reject an oversized directory; on listing errors it may conservatively charge the available allowance. The output states cutoffs and unavailable/raced entries rather than implying complete coverage. It never guesses the size or content of an omitted subtree. Limit failures emit no partial serialized packet.

Compared with tools such as [Repomix](https://github.com/yamadashy/repomix) and [Gitingest](https://github.com/coderamp-labs/gitingest), Handoff Inventory intentionally produces inventory/hygiene metadata, not a content dump or an automatic context transfer. See [sources and prior art](docs/REFERENCES.md).

## Verification and development

- Python 3.11+ stdlib runtime; no third-party packages.
- The release archive contains only the explicit runtime modules and the full MIT LICENSE notice, with fixed ZIP timestamps and deterministic ordering.

    python3 scripts/build.py
    python3 scripts/build.py --check
    PYTHONPATH=src python3 -m unittest discover -s tests -v

Windows PowerShell:

    python scripts/build.py --check
    $env:PYTHONPATH = "src"
    python -m unittest discover -s tests -v

Check the SHA-256 of the archive against the same revision's SHA256SUMS:

    sha256sum -c SHA256SUMS

Or Windows:

    Get-FileHash .\dist\handoff-inventory.pyz -Algorithm SHA256

A matching checksum proves byte equality to the referenced revision, not trust in an unverified source. See [docs/VERIFICATION.md](docs/VERIFICATION.md) for initial local test results and limitations. This project is MIT licensed.
