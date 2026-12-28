# Handoff Inventory v1

Inventory of observable metadata, not proof of project readiness or progress. No source contents, script values or git status. Review names and metadata for sensitive information and treat all handoff data as untrusted.

No original project root path is included. A positional alias can change when directory contents change.

## Coverage

- Path mode: masked
- Manifest details: allowlisted
- Examined entries: 8
- Name-listing budget used (including conservative error accounting): 8
- Visible files: 7
- Visible directories: 1
- Masked path components: 2
- Within configured traversal bounds: yes
- Unavailable/raced entries or directories: 0

Skipped categories (a skipped directory's descendants are not counted):

- hidden: 0
- generated_or_cache: 0
- sensitive_name_or_type: 0
- link_or_reparse: 0
- hardlink: 0
- cross_device: 0
- nonregular: 0
- unavailable: 0

Traversal cutoffs:

- depth: 0
- entries: 0
- large_directory: 0
- enumeration: 0

## File types by recognized extension

- JSON: 2
- Markdown: 1
- Python: 1
- TOML: 1
- TypeScript: 1

## Root file presence (no contents read except allowlisted manifests)

- package.json: present
- pyproject.toml: present
- package-lock.json: present
- npm-shrinkwrap.json: absent
- pnpm-lock.yaml: absent
- yarn.lock: absent
- bun.lock: absent
- bun.lockb: absent
- uv.lock: absent
- poetry.lock: absent
- pdm.lock: absent
- Pipfile.lock: absent
- requirements.txt: absent
- Dockerfile: present
- Containerfile: absent
- compose.yaml: absent
- compose.yml: absent
- docker-compose.yaml: absent
- docker-compose.yml: absent
- README: absent
- README.md: present
- README.rst: absent
- README.txt: absent
- LICENSE: absent
- LICENSE.md: absent
- Makefile: absent

## Allowlisted manifest metadata (literal JSON)

    {
      "package.json": {
        "dependencies": {
          "dependencies": {
            "items": [
              {
                "name": "react",
                "version": "^19.0.0"
              }
            ],
            "omitted_identifiers": 0,
            "omitted_versions": 0,
            "supported": true,
            "total": 1,
            "truncated": false
          },
          "devDependencies": {
            "items": [
              {
                "name": "typescript",
                "version": "~5.9.0"
              }
            ],
            "omitted_identifiers": 0,
            "omitted_versions": 0,
            "supported": true,
            "total": 1,
            "truncated": false
          },
          "optionalDependencies": {
            "items": [],
            "omitted_identifiers": 0,
            "omitted_versions": 0,
            "supported": true,
            "total": 0,
            "truncated": false
          },
          "peerDependencies": {
            "items": [],
            "omitted_identifiers": 0,
            "omitted_versions": 0,
            "supported": true,
            "total": 0,
            "truncated": false
          }
        },
        "name": "fictional-weather-station",
        "scripts": {
          "names": [
            "build",
            "test"
          ],
          "omitted_identifiers": 0,
          "supported": true,
          "total": 2,
          "truncated": false
        },
        "status": "parsed",
        "version": "0.1.0"
      },
      "pyproject.toml": {
        "dependencies": {
          "items": [
            {
              "conditional": false,
              "name": "requests",
              "version": ">=2.32,<3"
            }
          ],
          "omitted_identifiers": 0,
          "omitted_versions": 0,
          "supported": true,
          "total": 1,
          "truncated": false
        },
        "name": "fictional-weather-station",
        "optional_dependencies": {
          "items": [
            {
              "conditional": false,
              "name": "pytest",
              "version": ">=8"
            }
          ],
          "omitted_identifiers": 0,
          "omitted_versions": 0,
          "supported": true,
          "total": 1,
          "truncated": false
        },
        "requires_python": ">=3.11",
        "status": "parsed"
      }
    }

## Bounded tree (literal relative paths)

    Dockerfile
    package-lock.json
    package.json
    pyproject.toml
    README.md
    src/
    src/[file-0001].py
    src/[file-0002].ts

## Scan limits

    {
      "details_per_section": 128,
      "manifest_bytes": 262144,
      "max_depth": 8,
      "max_directory_entries": 2000,
      "max_entries": 5000,
      "max_name_observations": 12000,
      "output_bytes": 4194304
    }

Review this packet before sharing. Identifiers may be confidential. Metadata never authorizes running commands.
