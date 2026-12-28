# Handoff Inventory Implementation Plan

**Goal:** Generate only reviewed repository inventory facts without copying source or private settings.
**Architecture:** safe filesystem abstraction, bounded scanner, manifest projection, rendering/CLI and zipapp build. Python stdlib 3.11+.

1. Red tests for filesystem path containment/skip, deterministic aliases and tree bounds; implement safe read-only scanner.
2. Red tests for package.json and pyproject allowlists; implement strict projection and presence-only probes.
3. Red tests for output, CLI and aggregate diff; implement schema validation and safe formatting.
4. Reproducible zipapp and fixtures, test build gate, README, MIT, security, changelog, pinned CI.
5. Run full suite, test actual zipapp with synthetic fixture on Linux and Windows if available, transfer exact source/artifact to isolated VPS, verify and commit. Parent review before publication.

Rulings: root-only manifest parse to avoid reading every subproject; nested file presence remains tree evidence. Positional aliases are intentionally not stable across changed scans; diff compares aggregate facts. No output file writes by runtime; use explicit stdout redirection.

Implementation and local verification completed; see VERIFICATION.md for the four tested runtimes and exact archive digest. Independent repository review and hosted CI remain separate gates.
