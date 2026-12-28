from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from handoff_inventory.inventory import ScanOptions, scan


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="handoff-inventory-synthetic-")
        self.base = Path(self.temp.name)
        self.root = self.base / "private-root-name"
        self.root.mkdir()

    def tearDown(self):
        self.temp.cleanup()

    def write(self, relative, text="fictional"):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_masked_tree_is_deterministic_and_never_outputs_root_or_custom_names(self):
        self.write("src/acme-internal.py", "SOURCE-CANARY-NOT-OUTPUT")
        self.write("src/alpha.js")
        self.write("docs/roadmap.md")
        one = scan(self.root)
        two = scan(self.root)
        self.assertEqual(one, two)
        serialized = json.dumps(one)
        for excluded in ("private-root-name", str(self.base), "acme-internal", "roadmap", "SOURCE-CANARY-NOT-OUTPUT"):
            self.assertNotIn(excluded, serialized)
        self.assertEqual(one["summary"]["files"], 3)
        self.assertEqual(one["summary"]["languages"]["Python"], 1)
        self.assertEqual(one["summary"]["languages"]["JavaScript"], 1)
        self.assertTrue(any(row["path"].startswith("src/") and row["path"].endswith(".py") for row in one["tree"]))

    def test_ignore_sensitive_hidden_generated_and_archive_entries(self):
        self.write(".env.production", "ENV-CANARY")
        self.write(".git/config", "GIT-CANARY")
        self.write("node_modules/outer/private.js")
        self.write("dist/bundle.js")
        self.write(".venv/lib/data.py")
        self.write("src/customer-secret-token.json", "SECRET-CANARY")
        self.write("src/id_rsa", "KEY-CANARY")
        self.write("src/database.sqlite")
        self.write("src/backup.zip")
        self.write("src/normal.py")
        result = scan(self.root, ScanOptions(show_paths=True))
        output = json.dumps(result)
        for excluded in ("ENV-CANARY", "GIT-CANARY", "SECRET-CANARY", "KEY-CANARY", ".env.production", "customer-secret-token", "id_rsa", "outer", "bundle.js", "database.sqlite", "backup.zip"):
            self.assertNotIn(excluded, output)
        self.assertEqual(result["summary"]["files"], 1)
        self.assertTrue(any(x["path"] == "src/normal.py" for x in result["tree"]))

    def test_unsafe_relative_components_masked_even_when_show_paths(self):
        self.write("odd@example.invalid/sample.py")
        self.write("private-1234567890abcdef1234567890abcdef.txt")
        result = scan(self.root, ScanOptions(show_paths=True))
        output = json.dumps(result)
        self.assertNotIn("odd@example.invalid", output)
        self.assertNotIn("1234567890abcdef1234567890abcdef", output)
        self.assertTrue(result["summary"]["masked_components"] >= 1)

    def test_symlink_files_and_directories_are_not_traversed(self):
        outside = self.base / "outside"
        outside.mkdir()
        (outside / "package.json").write_text('{"name":"OUTSIDE-CANARY"}')
        try:
            (self.root / "linkdir").symlink_to(outside, target_is_directory=True)
            (self.root / "package.json").symlink_to(outside / "package.json")
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation not available on this platform")
        self.write("src/main.py")
        report = scan(self.root, ScanOptions(show_paths=True))
        self.assertNotIn("OUTSIDE-CANARY", json.dumps(report))
        self.assertFalse(any(row["path"].startswith("linkdir") for row in report["tree"]))
        self.assertEqual(report["summary"]["skipped"]["link_or_reparse"], 2)
        self.assertEqual(report["manifests"]["package.json"]["status"], "unsafe")

    def test_explicit_root_symlink_is_refused(self):
        link = self.base / "link"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation not available")
        from handoff_inventory.safefs import UnsafePath
        with self.assertRaises(UnsafePath):
            scan(link)

    def test_symlink_ancestor_is_refused(self):
        child = self.root / "nested"
        child.mkdir()
        link = self.base / "rootlink"
        try:
            link.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation not available")
        from handoff_inventory.safefs import UnsafePath
        with self.assertRaises(UnsafePath):
            scan(link / "nested")

    def test_hardlink_manifest_is_not_read(self):
        outside = self.base / "outside.json"
        outside.write_text('{"name":"OUTSIDE-HARDLINK-CANARY"}')
        try:
            os.link(outside, self.root / "package.json")
        except (OSError, NotImplementedError):
            self.skipTest("Hardlinks not available")
        result = scan(self.root)
        self.assertEqual(result["manifests"]["package.json"]["status"], "unsafe")
        self.assertNotIn("OUTSIDE-HARDLINK-CANARY", json.dumps(result))
        self.assertEqual(result["summary"]["skipped"]["hardlink"], 1)

    def test_depth_limit_explicitly_marks_partial(self):
        self.write("src/lib/deep/file.py")
        result = scan(self.root, ScanOptions(max_depth=1))
        self.assertFalse(result["summary"]["within_limits"])
        self.assertGreater(result["summary"]["cutoffs"]["depth"], 0)
        self.assertEqual(result["summary"]["files"], 0)

    def test_entry_limit_counts_examined_including_ignored(self):
        for i in range(8):
            self.write(f"file-{i}.py")
        result = scan(self.root, ScanOptions(max_entries=3))
        self.assertEqual(result["summary"]["examined"], 3)
        self.assertFalse(result["summary"]["within_limits"])
        self.assertEqual(result["summary"]["cutoffs"]["entries"], 1)

    def test_large_directory_skipped_whole_not_arbitrary_sample(self):
        d = self.root / "src"
        d.mkdir()
        for i in range(2001):
            (d / f"x{i}.py").touch()
        result = scan(self.root)
        self.assertEqual(result["summary"]["files"], 0)
        self.assertEqual(result["summary"]["cutoffs"]["large_directory"], 1)
        self.assertFalse(result["summary"]["within_limits"])

    def test_global_enumeration_budget_prevents_many_large_directory_reads(self):
        for directory in ("many-a", "many-b"):
            d = self.root / directory
            d.mkdir()
            for i in range(2001):
                (d / f"x{i}.py").touch()
        result = scan(self.root, ScanOptions(max_entries=3))
        self.assertFalse(result["summary"]["within_limits"])
        self.assertEqual(result["summary"]["cutoffs"]["enumeration"], 1)
        self.assertLessEqual(result["summary"]["listing_budget_used"], result["limits"]["max_name_observations"])
        self.assertEqual(result["summary"]["files"], 0)

    @unittest.skipUnless(os.name == "posix" and hasattr(os,"mkfifo"), "FIFO test uses POSIX")
    def test_fifo_manifest_is_not_read_or_blocked_on_open(self):
        os.mkfifo(self.root / "package.json")
        result = scan(self.root)
        self.assertEqual(result["manifests"]["package.json"]["status"], "unsafe")
        self.assertEqual(result["summary"]["skipped"]["nonregular"], 1)

    @unittest.skipUnless(os.name == "nt", "Windows junction test")
    def test_windows_junction_is_not_traversed_or_selected_as_root(self):
        import subprocess
        from handoff_inventory.safefs import UnsafePath
        target=self.base/"outside"
        target.mkdir()
        (target/"package.json").write_text('{"name":"JUNCTION-CANARY"}')
        junction=self.root/"junction"
        result=subprocess.run(["cmd.exe","/c","mklink","/J",str(junction),str(target)],
                              capture_output=True,check=False)
        if result.returncode:
            self.skipTest("junction creation not available")
        try:
            report=scan(self.root,ScanOptions(show_paths=True))
            self.assertEqual(report["summary"]["skipped"]["link_or_reparse"],1)
            self.assertNotIn("JUNCTION-CANARY",json.dumps(report))
            with self.assertRaises(UnsafePath):scan(junction)
        finally:
            os.rmdir(junction)

    def test_root_path_parent_traversal_refused(self):
        from handoff_inventory.safefs import UnsafePath
        with self.assertRaises(UnsafePath):
            scan(self.root / "..")

    def test_invalid_scan_options_rejected(self):
        with self.assertRaises(ValueError):
            scan(self.root, ScanOptions(max_depth=0))
        with self.assertRaises(ValueError):
            scan(self.root, ScanOptions(max_entries=20001))
        with self.assertRaises(ValueError):
            scan(self.root, ScanOptions(show_paths=True, counts_only=True))

    def test_no_code_or_presence_file_opened(self):
        from unittest.mock import patch
        self.write("src/private.py", "SOURCE-CANARY")
        self.write("README.md", "README-CANARY")
        self.write("package-lock.json", "LOCK-CANARY")
        self.write("Dockerfile", "DOCKER-CANARY")
        self.write("package.json", '{"name":"demo","scripts":{"dev":"SCRIPT-CANARY"}}')
        # The actual safe reader is wrapped, not replaced. Only the two
        # allowlisted manifests may pass through the read API.
        from handoff_inventory import safefs
        with patch.object(safefs.Directory, "read_regular", autospec=True, side_effect=safefs.Directory.read_regular) as spy:
            result = scan(self.root)
        names = [call.args[1] for call in spy.call_args_list]
        self.assertEqual(names, ["package.json"])
        output = json.dumps(result)
        for value in ("SOURCE-CANARY", "README-CANARY", "LOCK-CANARY", "DOCKER-CANARY", "SCRIPT-CANARY"):
            self.assertNotIn(value, output)


if __name__ == "__main__":
    unittest.main()
