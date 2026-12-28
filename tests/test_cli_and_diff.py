from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from handoff_inventory.cli import main
from handoff_inventory.inventory import ScanOptions, scan
from handoff_inventory.render import render
from handoff_inventory.compare import compare, load_inventory


class CliDiffTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="handoff-diff-synthetic-")
        self.base = Path(self.temp.name)
        self.root = self.base / "fixture-root"
        self.root.mkdir()
        (self.root / "hello.py").write_text("SOURCE-NEVER-OUTPUT")

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = main(args)
        return rc, out.getvalue(), err.getvalue()

    def test_json_and_markdown_cli_are_deterministic_and_private(self):
        rc, first, err = self.invoke(["scan", str(self.root), "--format", "json"])
        self.assertEqual((rc,err),(0,""))
        rc, second, _ = self.invoke(["scan", str(self.root), "--format", "json"])
        self.assertEqual(first,second)
        self.assertEqual(json.loads(first)["summary"]["files"],1)
        self.assertNotIn("SOURCE-NEVER",first)
        self.assertNotIn("fixture-root",first)
        rc, markdown, err = self.invoke(["scan", str(self.root)])
        self.assertEqual((rc,err),(0,""))
        self.assertTrue(markdown.startswith("# Handoff Inventory"))
        self.assertIn("    [file-0001].py",markdown)
        self.assertIn("not proof",markdown)
        self.assertNotIn("hello.py",markdown)

    def test_invalid_root_and_options_produce_no_partial_output(self):
        missing=self.base/"sensitive-missing-folder"
        rc,out,err=self.invoke(["scan",str(missing),"--format","json"])
        self.assertNotEqual(rc,0)
        self.assertEqual(out,"")
        self.assertNotIn("sensitive-missing-folder",err)
        rc,out,err=self.invoke(["scan",str(self.root),"--max-depth","99"])
        self.assertNotEqual(rc,0)
        self.assertEqual(out,"")

    def test_diff_aggregate_only_reports_numeric_and_presence_changes(self):
        before=scan(self.root)
        (self.root/"README.md").write_text("PRIVATE-README-CANARY")
        (self.root/"another.js").write_text("OTHER-CANARY")
        after=scan(self.root)
        result=compare(before,after)
        self.assertEqual(result["format"],"handoff-inventory-diff")
        self.assertEqual(result["counts"]["files"],{"before":1,"after":3,"delta":2})
        self.assertEqual(result["languages"]["JavaScript"]["delta"],1)
        self.assertIn({"file":"README.md","before":"absent","after":"present"},result["presence_changes"])
        serialized=json.dumps(result)
        for raw in ("PRIVATE-README-CANARY","OTHER-CANARY","another.js","hello.py","fixture-root"):
            self.assertNotIn(raw,serialized)
        self.assertIn("not proof",result["warning"])

    def test_diff_different_limits_reports_noncomparable_coverage(self):
        before=scan(self.root,ScanOptions(max_entries=2))
        after=scan(self.root,ScanOptions(max_entries=10))
        self.assertFalse(compare(before,after)["coverage"]["same_limits"])

    def test_diff_does_not_echo_unvalidated_input_and_rejects_malformed_summary(self):
        before=scan(self.root)
        after=scan(self.root)
        after["tree"][0]["path"]="UNTRUSTED-PATH-CANARY"
        after["warning"]="UNTRUSTED-WARNING-CANARY"
        result=compare(before,after)
        self.assertNotIn("UNTRUSTED-",json.dumps(result))
        after["summary"]["languages"]={"SECRET-NAME-CANARY":1}
        with self.assertRaises(ValueError):compare(before,after)
        after=scan(self.root)
        after["summary"]["files"]="SECRET-NUMBER-CANARY"
        with self.assertRaises(ValueError):compare(before,after)

    def test_diff_cli_reads_only_selected_regular_bounded_inventories(self):
        before=scan(self.root)
        (self.root/"extra.js").write_text("unused")
        after=scan(self.root)
        old=self.base/"old.json"
        new=self.base/"new.json"
        old.write_text(render(before,"json"),encoding="utf-8")
        new.write_text(render(after,"json"),encoding="utf-8")
        rc,out,err=self.invoke(["diff",str(old),str(new),"--format","json"])
        self.assertEqual((rc,err),(0,""))
        self.assertEqual(json.loads(out)["counts"]["files"]["delta"],1)
        invalid=self.base/"garbage.json"
        invalid.write_text('{"format":"other","private":"SECRET-CANARY"}')
        rc,out,err=self.invoke(["diff",str(old),str(invalid)])
        self.assertNotEqual(rc,0)
        self.assertEqual(out,"")
        self.assertNotIn("SECRET-CANARY",err)

    def test_diff_refuses_linked_manifest_input(self):
        old=self.base/"old.json"
        old.write_text(render(scan(self.root),"json"),encoding="utf-8")
        link=self.base/"alias.json"
        try: link.symlink_to(old)
        except (OSError,NotImplementedError):self.skipTest("symlink unavailable")
        rc,out,err=self.invoke(["diff",str(old),str(link)])
        self.assertNotEqual(rc,0)
        self.assertEqual(out,"")

    def test_diff_non_json_filename_rejected_before_read(self):
        path=self.base/"not-inventory.txt"
        path.write_text(render(scan(self.root),"json"),encoding="utf-8")
        with self.assertRaises(ValueError):load_inventory(path)
