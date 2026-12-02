import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "make_dataset.py"


class MakeDatasetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.copy = self.root / "copy"
        (self.copy / "arms").mkdir(parents=True)
        (self.copy / "arms" / "current.md").write_text("old skill\n")
        (self.copy / "manifest.json").write_text(json.dumps({"folders": {"round1": {}}}))
        self.run_dir = self.root / "run"
        self.run_dir.mkdir()
        self.arm = self.root / "short.md"
        self.arm.write_text("short skill\n")
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        for runner in ("claude", "codex"):
            fake = bin_dir / runner
            fake.write_text(f"#!/bin/sh\necho '{runner} 1.0'\n")
            fake.chmod(0o755)
        self.env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}

    def write_rows(self, item):
        row = {"arm": "short", "model": "claude:haiku", "case": "B01", "run": 1, "answer": "Fixed.",
               "judges": {"vendor": {"by": "codex:gpt-6.2-sol", "items": {item: True}}}}
        (self.run_dir / "results.jsonl").write_text(json.dumps(row) + "\n")

    def make(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), str(self.copy), str(self.run_dir), "--name", "round5",
                               "--about", "a test", *args], capture_output=True, text=True, env=self.env)

    def test_adds_the_rows_the_arm_and_the_folder(self):
        self.write_rows("facts-only")
        result = self.make("--arm", str(self.arm))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.copy / "data" / "round5" / "results.jsonl").read_text(),
                         (self.run_dir / "results.jsonl").read_text())
        self.assertEqual((self.copy / "arms" / "short.md").read_text(), "short skill\n")
        folder = json.loads((self.copy / "manifest.json").read_text())["folders"]["round5"]
        self.assertEqual(folder["rows"], 1)
        self.assertEqual(folder["arms"], ["short"])
        self.assertEqual(folder["judges"], ["vendor=codex:gpt-6.2-sol"])
        self.assertEqual(folder["cli_versions"], {"claude": "claude 1.0", "codex": "codex 1.0"})

    def test_item_outside_the_rubric_is_refused(self):
        self.write_rows("warning-first")
        result = self.make("--arm", str(self.arm))
        self.assertEqual(result.returncode, 2)
        self.assertIn("warning-first", result.stderr)
        self.assertFalse((self.copy / "data" / "round5").exists())

    def test_other_text_under_a_known_arm_name_is_refused(self):
        self.write_rows("facts-only")
        changed = self.root / "current.md"
        changed.write_text("new skill\n")
        result = self.make("--arm", str(self.arm), "--arm", str(changed))
        self.assertEqual(result.returncode, 2)
        self.assertIn("arms/current.md differs", result.stderr)
        self.assertEqual((self.copy / "arms" / "current.md").read_text(), "old skill\n")
