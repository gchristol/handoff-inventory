# Initial verification

All inputs were fictional fixtures created specifically for testing. No real user repository or data was scanned.

| Runtime | Tests discovered | Passed | Platform-specific skip | Exit |
| --- | ---: | ---: | --- | ---: |
| Linux, Python 3.12.16 | 37 | 36 | Windows junction | 0 |
| Linux, Python 3.14.4 | 37 | 36 | Windows junction | 0 |
| Windows, Python 3.11.9 | 37 | 36 | POSIX FIFO | 0 |
| Windows, Python 3.14.6 | 37 | 36 | POSIX FIFO | 0 |

The same source and standalone zipapp were tested, including actual zipapp CLI invocation, deterministic checksum and archive allowlist, exact synthetic Markdown/JSON example bytes, adversarial metadata projection, bounds and diff validation. Windows test runs used a separate temporary synthetic fixture directory; both junction tests passed. Linux FIFO tests passed. Static symlink, hardlink and ancestor checks passed where supported. Test-generated temporary files were removed.

The zipapp build is 48,755 bytes; SHA-256:
`d3b81d61c742b0ae41914e246b5f4f3d3ea2de1031a3eb221368ef8e598f92b0`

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

These are initial test results, not an external security audit or a guarantee for every filesystem. macOS was not tested. The tests establish the documented behavior for synthetic fixtures, not hostile concurrent filesystem mutation or perfect anonymization. Hosted CI should independently repeat the test/build checks on its standard runners.
