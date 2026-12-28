# Handoff Inventory design — v0.1

## Purpose
Transfer a compact local project inventory between people and tools without a source-code dump or invented status. Distinct from repository packers: emit bounded metadata, tree shape and allowlisted manifest fields; never execute, install, call git, read general source, traverse remote URLs or send data.

## Approach
A Python 3.11+ stdlib CLI and reproducible zipapp; no package installation needed. More portable than a shell script and easier to audit than a full agent/plugin. The scan command requires an explicit directory and emits deterministic JSON/Markdown to stdout. Diff compares aggregate facts in two previously created JSON inventories, not file contents or presumed progress.

## Privacy and filesystem
Default custom path components are replaced by stable-for-that-snapshot positional aliases and only known extensions/literal conventional names survive. An explicit --show-paths option enables restricted safe relative names; suspicious names remain skipped or masked. Root absolute path/basename never emitted. --counts-only omits manifest identifiers (project/dependency/script names and versions), keeping numeric facts plus masked tree. Identifiers may still be confidential in normal mode; patterns are incomplete; review all output. No path hashes that can be guessed via dictionary attack. Aliases can shift across snapshots; diff deliberately avoids path-level comparison.

Skip hidden entries, caches/generated/vendor dirs, sensitive-looking filenames, secrets/key/database/archive/log formats, symlinks/reparse points, hardlinks, nonregular files, cross-device dirs and unreadable/raced items. POSIX explicit root traversal and child opens are descriptor-relative, O_NOFOLLOW and O_DIRECTORY where applicable, bounded and validated against lstat identity. Windows uses local drive paths, locked validated directory handles and final-component OPEN_REPARSE_POINT; reject reparse points and check file type/identity before reading. Stable filesystem required; hostile concurrent modification/bind mounts are not sandboxed. No scan filesystem-root or parent-directory ambiguity. Never print raw path/error content.

Only read root package.json and pyproject.toml (256 KiB each); parse in memory with standard JSON/TOML. Whitelist safe-shaped project name/version, package script names (never values), dependency names and conservative version specifiers; reject URLs/file paths/custom tags/credentials, omit Python markers/extras details and non-version specs. No arbitrary config, README text, Dockerfile or lockfile parsing. Presence probe only for known root files. Malformed/unknown structures marked invalid/unsupported. Limit metadata collections to 128 detail items per section with total counts and omissions.

Tree limits: default 5,000 examined entries and depth 8, configurable up to 20,000 and depth 20; directories with over 2,000 immediate entries are skipped as a whole (not random slices), name observation budget min(40,000, 2 × entry cap + 2,000), max output 4 MiB serialized. Bounded deterministic order; explicit cutoff/error counts; complete means within configured bounds only, not full source coverage. Never infer git status/test status or progress.

## Verification
Synthetic fixtures plus adversarial unit and CLI tests (hidden/secrets, hardlink/symlink/junction where supported, malformed manifests, URL credentials, no script value/content leaks, root/path limits, literal rendering, deterministic repeated scans, diff validation, zipapp reproducibility). CI cross-platform Python 3.11/3.14 on standard runners.
