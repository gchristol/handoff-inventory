# Sources and prior art

Original implementation with fictional fixtures. No source code or real repository data was copied from these projects.

## Public specifications

- [npm package.json documentation](https://docs.npmjs.com/cli/v12/configuring-npm/package-json/) documents name, scripts, dependencies and version ranges. Scripts can contain executable commands, so this tool exports only their names.
- [Python Packaging User Guide: pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/) documents static project name, requires-python, dependencies and optional-dependencies. Our parser intentionally extracts a conservative subset rather than interpreting dynamic/tool-specific metadata.
- [Python os module](https://docs.python.org/3/library/os.html) describes descriptor-relative filesystem operations, stat and no-follow capabilities.
- [Microsoft CreateFileW](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew) documents file sharing and OPEN_REPARSE_POINT/BACKUP_SEMANTICS options.

## Landscape and scope

- [Repomix](https://github.com/yamadashy/repomix) packs repository file contents into AI-friendly output, with configurable filters and security checks.
- [Gitingest](https://github.com/coderamp-labs/gitingest) produces codebase digests and supports local or remote repositories.
- [repo-context-hooks](https://github.com/narendranathe/repo-context-hooks) focuses on agent continuity and includes a repohandoff component.

Handoff Inventory is narrower: local metadata-only inventory, deliberately no normal source reads, no Git or conversation history, no automatic agent integration, no code upload. It does not claim to replace these projects or invent repository trees.

The working name RepoHandoff was changed because a similar name was found in prior art. Preliminary exact-name searches did not find a directly competing software package called Handoff Inventory; this is not trademark clearance.
