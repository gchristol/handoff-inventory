# Initial verification

All inputs were fictional fixtures created specifically for testing. No real user repository or data was scanned.

| Runtime | Tests discovered | Passed | Platform-specific skip | Exit |
| --- | ---: | ---: | --- | ---: |
| Linux, Python 3.12.16 | 38 | 37 | Windows junction | 0 |
| Linux, Python 3.14.4 | 38 | 37 | Windows junction | 0 |
| Windows, Python 3.11.9 | 38 | 33 | POSIX FIFO and four symlink tests unavailable | 0 |
| Windows, Python 3.14.6 | 38 | 33 | POSIX FIFO and four symlink tests unavailable | 0 |

The same source and standalone zipapp were tested, including actual zipapp CLI invocation, deterministic checksum and archive allowlist, exact embedded full MIT license notice, exact synthetic Markdown/JSON example bytes, adversarial metadata projection, bounds and diff validation. Windows test runs used a separate temporary synthetic fixture directory; both junction tests passed. Linux FIFO tests passed. Static symlink, hardlink and ancestor checks passed where supported. In the initial, source-identical runtime build, Windows had 36 passes and one FIFO skip per interpreter; in the corrected archive retest, the four symlink tests skipped because symlink creation was unavailable. The Windows junction test and embedded license equality test both passed on both retests. No OS permissions or settings were changed to force a pass. Test-generated temporary files were removed.

The zipapp build is 49,932 bytes; SHA-256:
`3da52a46293b3a11e0fa0e06781fe96387f4c1a79459e7c1b20aebed3d086035`

Commands to reproduce:

```sh
python3 scripts/build.py --check
sha256sum -c SHA256SUMS
PYTHONPATH=src python3 -m unittest discover -s tests -v
python3 dist/handoff-inventory.pyz scan fixtures/demo --format json
```

Windows PowerShell:

```powershell
python scripts/build.py --check
$env:PYTHONPATH = 'src'
python -m unittest discover -s tests -v
python .\dist\handoff-inventory.pyz scan fixtures/demo --format json
```

Pre-publication review found the initial archive lacked the standalone MIT copyright/permission notice. Regression tests failed as expected; the build was fixed to embed the complete LICENSE with deterministic metadata. The four test suites above were rerun on the corrected artifact. No initial archive was published.

These are initial test results, not an external security audit or a guarantee for every filesystem. macOS was not tested. The tests establish the documented behavior for synthetic fixtures, not hostile concurrent filesystem mutation or perfect anonymization. Hosted CI should independently repeat the test/build checks on its standard runners.
