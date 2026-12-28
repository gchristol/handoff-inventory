#!/usr/bin/env python3
"""Build and verify a deterministic stdlib-only zipapp."""
from __future__ import annotations
import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"dist"/"handoff-inventory.pyz"
CHECKSUM=ROOT/"SHA256SUMS"
MODULES=("__init__.py","__main__.py","safefs.py","policy.py","manifests.py","inventory.py","compare.py","render.py","cli.py")


def artifact_bytes():
    buffer=io.BytesIO()
    sources={"__main__.py":b"from handoff_inventory.cli import main\nraise SystemExit(main())\n"}
    license_path=ROOT/"LICENSE"
    if not license_path.is_file() or license_path.is_symlink():
        raise ValueError("Missing or linked LICENSE.")
    # The standalone executable includes the complete copyright/permission
    # notice, even when distributed without the repository.
    sources["LICENSE"]=license_path.read_text(encoding="utf-8").encode("utf-8")
    for module in MODULES:
        path=ROOT/"src"/"handoff_inventory"/module
        if not path.is_file() or path.is_symlink():
            raise ValueError("Missing or linked expected runtime file.")
        # Universal line-ending normalization and fixed ZIP metadata make the
        # artifact independent of checkout line endings and filesystem times.
        sources["handoff_inventory/"+module]=path.read_text(encoding="utf-8").encode("utf-8")
    with zipfile.ZipFile(buffer,"w",compression=zipfile.ZIP_STORED) as archive:
        for name,content in sorted(sources.items()):
            info=zipfile.ZipInfo(name,(1980,1,1,0,0,0))
            info.compress_type=zipfile.ZIP_STORED
            info.create_system=3
            info.external_attr=0o100644 << 16
            archive.writestr(info,content)
    return buffer.getvalue()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true",help="Check artifact and SHA256SUMS against source bytes.")
    args=parser.parse_args()
    expected=artifact_bytes()
    digest=hashlib.sha256(expected).hexdigest()
    manifest=(digest+"  dist/handoff-inventory.pyz\n").encode("ascii")
    if args.check:
        if not OUT.is_file() or OUT.read_bytes()!=expected or not CHECKSUM.is_file() or CHECKSUM.read_bytes()!=manifest:
            raise SystemExit("Artifact/checksum differ from sources; regenerate with python scripts/build.py")
        print("Reproducible zipapp verified:",digest)
    else:
        OUT.parent.mkdir(parents=True,exist_ok=True)
        OUT.write_bytes(expected)
        CHECKSUM.write_bytes(manifest)
        print("Built dist/handoff-inventory.pyz:",digest)


if __name__=="__main__":
    main()
