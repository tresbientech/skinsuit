"""The installed parts of the parser: which files they are, and the protocol of the runtime."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import parser_families  # noqa: E402
import parser_parts  # noqa: E402
from test_hosts import PARSER_DATA  # noqa: E402


class PartsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.root = pathlib.Path(tmp.name) / "skinsuit" / "parser"
        self.root.mkdir(parents=True)

    def install(self, text):
        (self.root / "installed.json").write_text(text, encoding="utf-8")

    def test_missing_file_gives_none(self):
        self.assertIsNone(parser_parts.parts())

    def test_ids_name_the_runtime_and_the_model(self):
        self.install('{"runtime": "0a1f", "model": "9e"}')
        runtime, model = parser_parts.parts()
        self.assertEqual(runtime, self.root / "runtime" / "0a1f" / "skinsuit-parser")
        self.assertEqual(model, self.root / "model" / "9e")

    def test_windows_runtime_has_an_exe_name(self):
        self.install('{"runtime": "0a1f", "model": "9e"}')
        fake = types.SimpleNamespace(name="nt", environ=os.environ, path=os.path)
        with mock.patch.object(parser_parts, "os", fake):
            runtime, _ = parser_parts.parts()
        self.assertEqual(runtime.name, "skinsuit-parser.exe")

    def test_malformed_file_raises(self):
        for text in ("not json", "[]", '{"runtime": "0a"}', '{"runtime": 1, "model": "0a"}'):
            with self.subTest(text):
                self.install(text)
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    parser_parts.parts()

    def test_an_id_that_is_not_lowercase_hex_raises(self):
        for bad in ("0A", "../x", "a/b", "", "0a\n", "g1"):
            for name in ("runtime", "model"):
                with self.subTest(name=name, bad=bad):
                    self.install(json.dumps({"runtime": "0a", "model": "0a", name: bad}))
                    with self.assertRaisesRegex(ValueError, f"{name} is not lowercase hex"):
                        parser_parts.parts()

    def test_command_has_the_four_paths(self):
        command = parser_parts.command((pathlib.Path("rt"), pathlib.Path("md")), "in.json", "out.json")
        self.assertEqual(command[0], pathlib.Path("rt"))
        self.assertEqual(command[1], parser_parts.root.SKILL / "scripts")
        self.assertEqual(command[2:], [pathlib.Path("md"), "in.json", "out.json"])


@unittest.skipUnless(PARSER_DATA, "needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
class RuntimeProtocolTest(unittest.TestCase):
    def test_one_object_per_text_with_the_four_families(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_DATA_HOME": PARSER_DATA}):
            src, out = pathlib.Path(tmp, "in.json"), pathlib.Path(tmp, "out.json")
            src.write_text(json.dumps(["The backup file path list is long.", ""]), encoding="utf-8")
            subprocess.run(parser_parts.command(parser_parts.parts(), src, out), check=True, capture_output=True)
            found = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(src.exists(), "the runtime deletes its input")
            if os.name != "nt":
                self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        self.assertEqual([set(f) for f in found], [set(parser_families.FAMILIES)] * 2)
        self.assertEqual(found[0]["noun-stack"], ["file path list"])
        self.assertEqual(found[1], {family: [] for family in parser_families.FAMILIES})


if __name__ == "__main__":
    unittest.main()
