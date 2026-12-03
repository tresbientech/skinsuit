import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class DigestTest(unittest.TestCase):
    def compile(self, root, *args):
        return subprocess.run([sys.executable, str(root / "scripts" / "compile_digest.py"), *args], capture_output=True, text=True)

    def test_committed_digest_is_fresh_and_short(self):
        self.assertEqual(self.compile(ROOT, "--check").returncode, 0)
        self.assertLessEqual(len((ROOT / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8")), 10_000)

    def test_both_em_dash_lists_have_a_line_with_their_language(self):
        digest = (ROOT / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8")
        self.assertIn("- `em-dash` [en]: ", digest)
        self.assertIn("- `em-dash` [fr]: ", digest)

    def test_check_fails_after_a_marked_line_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            shutil.copytree(ROOT / "skills", root / "skills")
            shutil.copytree(ROOT / "scripts", root / "scripts")
            shutil.copy(ROOT / "AGENTS.md", root / "AGENTS.md")
            skill = root / "skills" / "skinsuit" / "SKILL.md"
            skill.write_text(skill.read_text(encoding="utf-8").replace("Do not restate the question.", "Do not restate it."), encoding="utf-8")
            digest = (root / "skills" / "skinsuit" / "digest.md").read_bytes()
            result = self.compile(root, "--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("stale", result.stderr)
            self.assertEqual((root / "skills" / "skinsuit" / "digest.md").read_bytes(), digest)
            self.assertEqual(self.compile(root).returncode, 0)
            self.assertEqual(self.compile(root, "--check").returncode, 0)
            (root / "AGENTS.md").write_text("old\n", encoding="utf-8")
            result = self.compile(root, "--check")
            self.assertEqual(result.returncode, 1)
            self.assertIn("AGENTS.md is stale", result.stderr)


if __name__ == "__main__":
    unittest.main()
