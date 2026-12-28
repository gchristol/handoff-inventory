from __future__ import annotations
import ast
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
ARTIFACT=ROOT/"dist"/"handoff-inventory.pyz"

class BuildTests(unittest.TestCase):
    def test_artifact_matches_reproducible_build_and_checksum(self):
        result=subprocess.run([sys.executable,str(ROOT/"scripts"/"build.py"),"--check"],
                              capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        digest=hashlib.sha256(ARTIFACT.read_bytes()).hexdigest()
        self.assertEqual((ROOT/"SHA256SUMS").read_text().strip(),digest+"  dist/handoff-inventory.pyz")

    def test_zipapp_exact_runtime_allowlist_no_fixtures_or_configs(self):
        names={"__main__.py","handoff_inventory/__init__.py","handoff_inventory/__main__.py",
               "handoff_inventory/safefs.py","handoff_inventory/policy.py","handoff_inventory/manifests.py",
               "handoff_inventory/inventory.py","handoff_inventory/compare.py",
               "handoff_inventory/render.py","handoff_inventory/cli.py"}
        with zipfile.ZipFile(ARTIFACT) as archive:
            self.assertEqual(set(archive.namelist()),names | {"LICENSE"})
            self.assertEqual(len(archive.namelist()),len(names)+1)
            self.assertTrue(all(info.date_time==(1980,1,1,0,0,0) for info in archive.infolist()))
            self.assertIsNone(archive.testzip())
            for name in names:
                code=ast.parse(archive.read(name).decode("utf-8"))
                for node in ast.walk(code):
                    if isinstance(node,ast.Import):
                        modules=[n.name.split(".")[0] for n in node.names]
                    elif isinstance(node,ast.ImportFrom):
                        modules=[(node.module or "").split(".")[0]]
                    else:continue
                    self.assertFalse(set(modules)&{"subprocess","socket","urllib","requests","http","ftplib","telnetlib"},name)
                for node in ast.walk(code):
                    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute):
                        self.assertNotIn(node.func.attr,{"system","popen","spawnl","spawnlp","spawnv","spawnvp"},name)

    def test_standalone_zipapp_contains_complete_mit_notice(self):
        with zipfile.ZipFile(ARTIFACT) as archive:
            self.assertEqual(archive.read("LICENSE"),
                             (ROOT/"LICENSE").read_text(encoding="utf-8").encode("utf-8"))

    def test_real_zipapp_entry_point_synthetic_fixture(self):
        result=subprocess.run([sys.executable,str(ARTIFACT),"scan",str(ROOT/"fixtures"/"demo"),"--format","json"],
                              capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(result.stderr,"")
        data=json.loads(result.stdout)
        self.assertEqual(data["summary"]["files"],7)
        self.assertEqual(data["manifests"]["package.json"]["name"],"fictional-weather-station")
        self.assertEqual(data["manifests"]["package.json"]["scripts"]["names"],["build","test"])
        self.assertNotIn("SYNTHETIC-SCRIPT-VALUE",result.stdout)
        self.assertEqual(data["presence"]["Dockerfile"],"present")
        self.assertNotIn("FROM scratch",result.stdout)
        self.assertFalse(data["disclosure"]["paths"]=="safe-relative")

    def test_examples_are_exact_current_zipapp_outputs(self):
        for fmt, suffix in (("json","json"),("markdown","md")):
            result=subprocess.run([sys.executable,str(ARTIFACT),"scan",str(ROOT/"fixtures"/"demo"),"--format",fmt],
                                  capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr.decode("utf-8","replace"))
            self.assertEqual(result.stdout,(ROOT/"docs"/("example-inventory."+suffix)).read_bytes())
