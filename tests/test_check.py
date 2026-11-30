"""Run as `python3 -m unittest discover -s tests` from the repo root. Calls check.py as a command."""

import pathlib
import subprocess
import sys
import tempfile
import unittest

CHECK = pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts" / "check.py"

CLEAN = "# Title\n\nThe script reads the file and prints the result.\n"
HIT = "# Title\n\nThe class serves as a base.\n"


class CheckTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def write(self, name, text):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def run_check(self, *args, isolated=False):
        flags = ["-I", "-S"] if isolated else []
        return subprocess.run([sys.executable, *flags, str(CHECK), *args], capture_output=True, text=True)

    def test_hit_exits_1_with_family_and_line(self):
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("a.md:3 copula-substitute: serves as", out.stdout)

    def test_clean_exits_0(self):
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_skip_family_drops_the_hit(self):
        out = self.run_check("--skip-family", "copula-substitute", self.write("a.md", HIT))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_unknown_family_is_an_error(self):
        out = self.run_check("--skip-family", "no-such-family", self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 2)

    def test_isolated_run_without_site_packages(self):
        for text, code in ((HIT, 1), (CLEAN, 0)):
            with self.subTest(code=code):
                out = self.run_check(self.write("a.md", text), isolated=True)
                self.assertEqual(out.returncode, code, out.stderr)
                self.assertIn("only the regex bans ran", out.stderr)

    def test_line_after_a_long_fence(self):
        text = "# T\n\n```\n" + "x\n" * 100 + "```\n- **Label:** text\n"
        out = self.run_check(self.write("a.md", text))
        self.assertIn("a.md:105 bold-header-bullet: - **Label:**", out.stdout)

    def test_front_matter_is_not_checked(self):
        text = "---\ndescription: The class serves as a base.\n---\n\n" + CLEAN
        out = self.run_check(self.write("a.md", text))
        self.assertEqual(out.returncode, 0, out.stdout)


if __name__ == "__main__":
    unittest.main()
