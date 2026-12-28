from __future__ import annotations
import json
import tempfile
import unittest
from pathlib import Path
from handoff_inventory.inventory import ScanOptions, scan


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="handoff-fixture-")
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def write_package(self, data):
        (self.root / "package.json").write_text(json.dumps(data), encoding="utf-8")

    def test_package_allowlist_drops_script_values_urls_and_unlisted_fields(self):
        self.write_package({
            "name": "demo-project", "version": "1.2.3",
            "scripts": {"build": "RUN-CANARY-NEVER-EXECUTE", "test:unit": "SECRET-SCRIPT-VALUE", "unsafe\nlabel": "OTHER"},
            "dependencies": {"react": "^19.0.0", "opaque": "https://user:URL-CANARY@example.invalid/private",
                             "@scope/example": "~2.1.0", "package-token": "1.0.0"},
            "devDependencies": {"tool": ">=1.0.0 <2.0.0"},
            "repository": {"url": "https://private.invalid/REPO-CANARY"},
            "config": {"secret": "EXTRA-CANARY"},
        })
        report = scan(self.root)
        p = report["manifests"]["package.json"]
        self.assertEqual(p["status"], "parsed")
        self.assertEqual(p["name"], "demo-project")
        self.assertEqual(p["version"], "1.2.3")
        self.assertEqual(p["scripts"]["names"], ["build", "test:unit"])
        deps = {d["name"]: d["version"] for d in p["dependencies"]["dependencies"]["items"]}
        self.assertEqual(deps["react"], "^19.0.0")
        self.assertEqual(deps["@scope/example"], "~2.1.0")
        self.assertIsNone(deps["opaque"])
        self.assertNotIn("package-token", deps)
        text = json.dumps(report)
        for canary in ("RUN-CANARY", "SECRET-SCRIPT-VALUE", "URL-CANARY", "REPO-CANARY", "EXTRA-CANARY", "unsafe\\nlabel"):
            self.assertNotIn(canary, text)

    def test_python_static_metadata_and_no_markers_or_direct_refs(self):
        (self.root / "pyproject.toml").write_text("""
[project]
name = "demo-python"
requires-python = ">=3.11"
dependencies = ["requests>=2.0,<3", "private-wheel @ https://user:URL-CANARY@example.invalid/file", "other[unsafeextra]>=1.2; os_name == 'MARKER-CANARY'"]
description = "DESC-CANARY"
[project.optional-dependencies]
dev = ["pytest>=8"]
[tool.example]
secret = "TOOL-CANARY"
""", encoding="utf-8")
        report = scan(self.root)
        p = report["manifests"]["pyproject.toml"]
        self.assertEqual(p["status"], "parsed")
        self.assertEqual(p["name"], "demo-python")
        self.assertEqual(p["requires_python"], ">=3.11")
        deps = {d["name"]: d for d in p["dependencies"]["items"]}
        self.assertEqual(deps["requests"]["version"], ">=2.0,<3")
        self.assertIsNone(deps["private-wheel"]["version"])
        self.assertEqual(deps["other"]["version"], ">=1.2")
        self.assertTrue(deps["other"]["conditional"])
        self.assertEqual(p["optional_dependencies"]["items"][0]["name"], "pytest")
        text = json.dumps(report)
        for canary in ("unsafeextra", "URL-CANARY", "MARKER-CANARY", "DESC-CANARY", "TOOL-CANARY"):
            self.assertNotIn(canary, text)

    def test_counts_only_excludes_custom_paths_and_manifest_identifiers(self):
        self.write_package({"name":"private-name","version":"1.0.0","scripts":{"internal-script":"value"},"dependencies":{"unique-dependency":"^1.2.3"}})
        (self.root / "private-filename.py").write_text("unused")
        p = scan(self.root, ScanOptions(counts_only=True))
        serialized = json.dumps(p)
        for raw in ("private-name", "internal-script", "unique-dependency", "^1.2.3", "private-filename"):
            self.assertNotIn(raw, serialized)
        info = p["manifests"]["package.json"]
        self.assertEqual(info["scripts"]["total"], 1)
        self.assertEqual(info["dependencies"]["dependencies"]["total"], 1)
        self.assertEqual(info["dependencies"]["dependencies"]["items"], [])

    def test_malformed_duplicate_json_and_toml_do_not_echo_data(self):
        (self.root / "package.json").write_text('{"name":"CANARY1","name":"CANARY2"}')
        (self.root / "pyproject.toml").write_text("[project\nvalue = 'CANARY3'")
        result = scan(self.root)
        self.assertEqual(result["manifests"]["package.json"]["status"], "invalid")
        self.assertEqual(result["manifests"]["pyproject.toml"]["status"], "invalid")
        self.assertNotIn("CANARY", json.dumps(result))

    def test_manifest_size_cap(self):
        (self.root / "package.json").write_bytes(b"x" * (256 * 1024 + 1))
        result = scan(self.root)
        self.assertEqual(result["manifests"]["package.json"]["status"], "too_large")

    def test_non_pep621_pyproject_not_interpreted(self):
        (self.root / "pyproject.toml").write_text('[tool.poetry]\nname = "CANARY-NAME"\n')
        result = scan(self.root)
        self.assertEqual(result["manifests"]["pyproject.toml"]["status"], "unsupported")
        self.assertNotIn("CANARY-NAME", json.dumps(result))

    def test_manifest_details_cap_and_presence_only(self):
        deps = {f"dependency-{i:03d}": "^1.0.0" for i in range(140)}
        self.write_package({"dependencies": deps})
        for name in ("README.md", "Dockerfile", "compose.yaml", "package-lock.json", "uv.lock"):
            (self.root / name).write_text("CONTENTS-CANARY")
        result = scan(self.root)
        details = result["manifests"]["package.json"]["dependencies"]["dependencies"]
        self.assertEqual(details["total"], 140)
        self.assertEqual(len(details["items"]), 128)
        self.assertTrue(details["truncated"])
        for name in ("README.md","Dockerfile","compose.yaml","package-lock.json","uv.lock"):
            self.assertEqual(result["presence"][name], "present")
        self.assertNotIn("CONTENTS-CANARY", json.dumps(result))

    def test_nested_manifest_presence_only(self):
        (self.root / "src").mkdir()
        (self.root / "src" / "package.json").write_text('{"name":"NESTED-CANARY"}')
        result = scan(self.root)
        self.assertEqual(result["manifests"]["package.json"]["status"], "absent")
        self.assertTrue(any(x["path"] == "src/package.json" for x in result["tree"]))
        self.assertNotIn("NESTED-CANARY", json.dumps(result))

    def test_python_long_identifier_not_silently_truncated(self):
        (self.root / "pyproject.toml").write_text('[project]\nname = "demo"\ndependencies = ["'+ "a-b-"*40 +'long"]\n')
        p=scan(self.root)["manifests"]["pyproject.toml"]
        self.assertEqual(p["status"],"parsed")
        self.assertEqual(p["dependencies"]["items"],[])
        self.assertEqual(p["dependencies"]["omitted_identifiers"],1)
