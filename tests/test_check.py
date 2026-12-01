"""Run as `python3 -m unittest discover -s tests` from the repo root. Calls check.py as a command."""

import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"
CHECK = SCRIPTS / "check.py"
sys.path.insert(0, str(SCRIPTS))
import check  # noqa: E402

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
        # An empty data folder, so that a venv of the parser on this machine stays out of the run.
        # A config folder of its own, so that the settings of this machine stay out too.
        env = {**os.environ, "XDG_DATA_HOME": str(self.dir / "data"), "XDG_CONFIG_HOME": str(self.dir / "config")}
        return subprocess.run([sys.executable, *flags, str(CHECK), *args], capture_output=True, text=True, env=env)

    def test_hit_exits_1_with_family_and_line(self):
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("a.md:3 copula-substitute: serves as", out.stdout)

    def test_clean_exits_0(self):
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_off_family_in_settings_drops_the_hit(self):
        self.write(".skinsuit.json", '{"families": {"copula-substitute": "off"}}')
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_unknown_family_in_settings_exits_2(self):
        self.write(".skinsuit.json", '{"families": {"no-such-family": "off"}}')
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 2)
        self.assertIn("unknown family 'no-such-family'", out.stderr)

    def test_settings_files_are_printed(self):
        project = self.write(".skinsuit.json", "{}")
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        user = self.write("config/skinsuit/config.json", "{}")
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertIn(f"settings: {user}\nsettings: {project}\n", out.stderr)

    def test_english_families_skip_a_french_file(self):
        text = "# Titre\n\nLe fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte.\n"
        out = self.run_check(self.write("a.md", text))
        self.assertEqual(out.returncode, 0, out.stdout)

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


class ReRunTest(unittest.TestCase):
    """check.py without the parser runs itself again under a ready venv."""

    def test_runs_again_under_the_venv(self):
        with mock.patch.object(check, "load_parser", return_value=None), \
                mock.patch.object(check.parser_env, "status", return_value="ready"), \
                mock.patch.object(check.parser_env, "in_venv", return_value=False), \
                mock.patch.object(check.subprocess, "run", return_value=mock.Mock(returncode=1)) as run:
            self.assertEqual(check.main(["draft.md"]), 1)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:2], [str(check.parser_env.python()), "-I"])
        self.assertEqual(cmd[-1], "draft.md")

    def test_no_second_run_from_the_venv(self):
        # The run reads the settings, so its draft and its config folder are in a temporary folder.
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": os.path.join(tmp, "config")}), \
                mock.patch.object(check, "load_parser", return_value=None), \
                mock.patch.object(check.parser_env, "status", return_value="ready"), \
                mock.patch.object(check.parser_env, "in_venv", return_value=True), \
                mock.patch.object(check.subprocess, "run") as run, \
                mock.patch("sys.stderr"), mock.patch("sys.stdout"):
            draft = pathlib.Path(tmp, "draft.md")
            draft.write_text(CLEAN, encoding="utf-8")
            check.main([str(draft)])
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
