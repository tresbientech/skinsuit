"""Repo mode of check.py. Builds small git repos in a temporary folder.

Cases that need the parser skip when SKINSUIT_TEST_PARSER_DATA is unset (see test_hosts.py)
or markdown-it is missing. Cases without the parser run check.py under python3 -I -S.
"""

import contextlib
import io
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check  # noqa: E402
from test_hosts import PARSER_DATA  # noqa: E402

CLEAN = "# Title\n\nThe script reads the file and prints the result.\n"
REGEX_HIT = "# Title\n\nThe class serves as a base for the others.\n"
NOUN_STACKS = "# Title\n\n" + "The backup file path list is long.\n\n" * 12


def git(repo, *args):
    subprocess.run(["git", "-C", repo, *args], check=True, capture_output=True)


class RepoTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = tmp.name
        # A config folder with no file, so that the settings of this machine stay out of the run.
        self.config = str(pathlib.Path(self.repo, ".config"))
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")

    def write(self, name, text):
        path = pathlib.Path(self.repo, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        git(self.repo, "add", name)

    def commit(self):
        git(self.repo, "commit", "-q", "-m", "x")

    def scan(self, *args):
        """In-process run with the parser: (exit code, stdout)."""
        out = io.StringIO()
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": self.config, "XDG_DATA_HOME": PARSER_DATA or ""}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            try:
                code = check.main([*args, self.repo])
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue()

    def isolated(self, *args):
        """Run without site-packages and with an empty data folder, so without the parser."""
        env = {**os.environ, "XDG_DATA_HOME": str(pathlib.Path(self.repo, ".data")), "XDG_CONFIG_HOME": self.config}
        return subprocess.run(
            [sys.executable, "-I", "-S", str(SCRIPTS / "check.py"), *args],
            capture_output=True, text=True, env=env,
        )


class WithoutParserTest(RepoTest):
    def test_regex_hit_exits_1(self):
        self.write("a.md", REGEX_HIT)
        out = self.isolated(self.repo)
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("a.md:3 copula-substitute [en]: serves as", out.stdout)

    def test_skip_glob_adds_no_hit(self):
        self.write("a.md", CLEAN)
        self.write("gen/b.md", REGEX_HIT)
        self.assertEqual(self.isolated("--skip", "gen/*", self.repo).returncode, 0)

    def test_pathspec_limits_the_scan(self):
        self.write("docs/a.md", CLEAN)
        self.write("b.md", REGEX_HIT)
        self.assertEqual(self.isolated(self.repo, "docs").returncode, 0)

    def test_parser_options_exit_2(self):
        self.write("a.md", CLEAN)
        for option in (["--rate-cap", "6"], ["--allow", "x"], ["--against", "HEAD"]):
            with self.subTest(option[0]):
                self.assertEqual(self.isolated(*option, self.repo).returncode, 2)

    def test_against_needs_a_repo(self):
        path = pathlib.Path(self.repo, "a.md")
        path.write_text(CLEAN, encoding="utf-8")
        self.assertEqual(self.isolated("--skip", "x", str(path)).returncode, 2)

    def test_indented_code_is_not_checked(self):
        self.write("a.md", "# Title\n\nText.\n\n    The class serves as a base.\n")
        self.assertEqual(self.isolated(self.repo).returncode, 0)

    def test_off_family_in_the_settings_of_the_repo_drops_the_hit(self):
        self.write("a.md", REGEX_HIT)
        pathlib.Path(self.repo, ".skinsuit.json").write_text('{"families": {"copula-substitute": "off"}}', encoding="utf-8")
        self.assertEqual(self.isolated(self.repo).returncode, 0)


@unittest.skipUnless(PARSER_DATA, "needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
class WithParserTest(RepoTest):
    def test_rate_above_cap_exits_1(self):
        self.write("a.md", NOUN_STACKS)
        code, out = self.scan("--rate-cap", "6")
        self.assertEqual(code, 1, out)
        self.assertIn("noun-stack", out)

    def test_rate_without_cap_exits_0(self):
        self.write("a.md", NOUN_STACKS)
        code, out = self.scan()
        self.assertEqual(code, 0, out)

    def test_clean_text_exits_0(self):
        self.write("a.md", CLEAN)
        code, out = self.scan("--rate-cap", "6")
        self.assertEqual(code, 0, out)

    def test_against_fact_changes_exit_1(self):
        old = "# Title\n\nSee [the docs](https://a.example/x) for 3 steps.\n\n```sh\nls\n```\n"
        changed = {
            "heading": old.replace("# Title", "# Other"),
            "fence": old.replace("ls", "ls -l"),
            "link": old.replace("a.example", "b.example"),
            "number": old.replace("3 steps", "4 steps"),
        }
        self.write("a.md", old)
        self.commit()
        for kind, text in changed.items():
            with self.subTest(kind):
                self.write("a.md", text)
                self.assertEqual(self.scan("--against", "HEAD")[0], 1)

    def test_against_wording_change_exits_0(self):
        self.write("a.md", "# Title\n\nSee [the docs](https://a.example/x) for 3 steps.\n")
        self.commit()
        self.write("a.md", "# Title\n\nThe 3 steps are in [the docs](https://a.example/x).\n")
        code, out = self.scan("--against", "HEAD")
        self.assertEqual(code, 0, out)

    def test_allow_passes_listed_and_fails_unlisted(self):
        # The hit sits in its own section, and the second section adds words to keep the rate under the cap.
        self.write("a.md", "# One\n\nThe backup file path is long.\n\n# Two\n\n" + "The script reads the file and prints the result.\n\n" * 40)
        _, out = self.scan()
        hits = [line for line in out.splitlines() if " noun-stack: " in line]
        self.assertEqual(len(hits), 1, out)
        found = hits[0].split(" noun-stack: ", 1)[1]
        allow = pathlib.Path(self.repo, "allow.txt")
        allow.write_text(f"## False hits\n\n- `a.md` noun-stack: `{found}`\n", encoding="utf-8")
        self.assertEqual(self.scan("--allow", str(allow))[0], 0)
        allow.write_text("## False hits\n\n- `a.md` noun-stack: `other`\n", encoding="utf-8")
        self.assertEqual(self.scan("--allow", str(allow))[0], 1)

    def test_off_parser_family_gives_no_hit(self):
        self.write("a.md", NOUN_STACKS)
        self.assertIn(" noun-stack: ", self.scan()[1])
        pathlib.Path(self.repo, ".skinsuit.json").write_text('{"families": {"noun-stack": "off"}}', encoding="utf-8")
        self.assertNotIn(" noun-stack: ", self.scan()[1])

    def test_draft_with_no_detected_language_is_parsed(self):
        self.write("a.md", "# T\n\nThe backup file path list is long.\n")
        self.assertIn(" noun-stack: ", self.scan()[1])

    def test_french_file_is_not_parsed(self):
        self.write("a.md", CLEAN)
        words = self.scan()[1].splitlines()[-1]
        self.write("b.md", "# Titre\n\nLe hook lit la réponse de l'hôte, et il garde les erreurs pour la prochaine demande de la session.\n")
        self.assertEqual(self.scan()[1].splitlines()[-1], words)

    def test_invalid_rev_exits_2(self):
        self.write("a.md", CLEAN)
        self.commit()
        self.assertEqual(self.scan("--against", "no-such-rev")[0], 2)

    def test_file_absent_at_rev_is_not_compared(self):
        self.write("a.md", CLEAN)
        self.commit()
        self.write("b.md", "# New\n\nThe script reads the file and prints the result 7 times.\n")
        code, out = self.scan("--against", "HEAD")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
