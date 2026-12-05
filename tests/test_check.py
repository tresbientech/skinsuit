"""Run as `python3 -m unittest discover -s tests` from the repo root. Calls check.py as a command."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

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
        # An empty data folder, so that the parser parts of this machine stay out of the run.
        # A config folder of its own, so that the settings of this machine stay out too.
        env = {**os.environ, "XDG_DATA_HOME": str(self.dir / "data"), "XDG_CONFIG_HOME": str(self.dir / "config")}
        return subprocess.run([sys.executable, *flags, str(CHECK), *args], capture_output=True, text=True, env=env)

    def test_hit_exits_1_with_family_and_line(self):
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("a.md:3 copula-substitute [en]: serves as", out.stdout)

    def test_clean_exits_0(self):
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_off_family_in_settings_drops_the_hit(self):
        self.write(".skinsuit.json", '{"families": {"copula-substitute": "off"}}')
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_off_group_in_settings_drops_the_hits_of_its_families(self):
        self.write(".skinsuit.json", '{"families": {"inflated-claims": "off"}}')
        out = self.run_check(self.write("a.md", HIT))
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_a_reply_only_family_still_hits_a_draft(self):
        self.write(".skinsuit.json", '{"families": {"copula-substitute": "reply-only"}}')
        out = self.run_check(self.write("a.md", HIT))
        self.assertIn("a.md:3 copula-substitute [en]: serves as", out.stdout)

    def test_unknown_family_in_settings_exits_2(self):
        self.write(".skinsuit.json", '{"families": {"no-such-family": "off"}}')
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertEqual(out.returncode, 2)
        self.assertIn("unknown family or group 'no-such-family'", out.stderr)

    def test_settings_files_are_printed(self):
        project = self.write(".skinsuit.json", "{}")
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        user = self.write("config/skinsuit/config.json", "{}")
        out = self.run_check(self.write("a.md", CLEAN))
        self.assertIn(f"settings: {user}\nsettings: {project}\n", out.stderr)

    def test_english_families_hit_a_french_file(self):
        text = "# Titre\n\nLe fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte.\n"
        out = self.run_check(self.write("a.md", text))
        self.assertEqual(out.returncode, 1, out.stdout)
        self.assertIn("a.md:3 banned-vocab [en]: robust", out.stdout)

    def test_the_hits_of_a_group_are_counted_after_the_hit_lines(self):
        text = "# Title\n\nYou might think that the cache is slow.\n\nTo be clear, this is fine.\n"
        *hits, group = self.run_check(self.write("a.md", text)).stdout.splitlines()
        self.assertEqual([line.rpartition("/")[2] for line in hits], ["a.md:3 straw-argument [en]: You might think", "a.md:5 straw-argument [en]: To be clear"])
        self.assertEqual(group, "false-contrast [en]: 2 hits -> State the claim. Drop the denial.")

    def test_one_hit_of_a_group_is_counted_in_the_singular(self):
        out = self.run_check(self.write("a.md", HIT))
        self.assertIn("\ninflated-claims [en]: 1 hit -> State the fact and its size.\n", out.stdout)

    def test_a_group_has_one_line_per_language_with_the_fix_in_that_language(self):
        french = "# Titre\n\nLa classe fait office de base pour le fichier, et la commande le lit dans le dossier de la session.\n"
        out = self.run_check(self.write("a.md", HIT), self.write("b.md", french))
        self.assertIn("\ninflated-claims [en]: 1 hit -> State the fact and its size.\n", out.stdout)
        self.assertIn("\ninflated-claims [fr]: 1 hit -> Énonce le fait et sa mesure.\n", out.stdout)

    def test_the_groups_count_over_all_files_in_the_order_of_their_first_hit(self):
        second = "# Title\n\nYou might think that the cache is slow.\n\nThe class serves as a base.\n"
        out = self.run_check(self.write("a.md", HIT), self.write("b.md", second))
        self.assertEqual(out.stdout.splitlines()[-2:], ["inflated-claims [en]: 2 hits -> State the fact and its size.",
                                                        "false-contrast [en]: 1 hit -> State the claim. Drop the denial."])

    def test_a_clean_file_has_no_group_line(self):
        self.assertNotIn(" -> ", self.run_check(self.write("a.md", CLEAN)).stdout)

    def test_a_hit_of_a_list_without_a_group_is_in_no_group_line(self):
        self.write("mine.txt", "! Family: mine\n! Phrasing: p\n! Match: zork\n! Clean: b\nzork\n")
        self.write(".skinsuit.json", '{"markers": {"en": ["mine.txt"]}}')
        out = self.run_check(self.write("a.md", "# Title\n\nThe script reads the zork file and prints the result.\n"))
        self.assertIn("a.md:3 mine [en]: zork", out.stdout)
        self.assertNotIn(" -> ", out.stdout)

    def test_isolated_run_without_site_packages(self):
        for text, code in ((HIT, 1), (CLEAN, 0)):
            with self.subTest(code=code):
                out = self.run_check(self.write("a.md", text), isolated=True)
                self.assertEqual(out.returncode, code, out.stderr)
                self.assertIn("only the marker lists ran", out.stderr)

    def test_line_after_a_long_fence(self):
        text = "# T\n\n```\n" + "x\n" * 100 + "```\n- Fast \u2014 yes\n"
        out = self.run_check(self.write("a.md", text))
        self.assertIn("a.md:105 em-dash [en]: \u2014", out.stdout)
        self.assertNotIn("em-dash [fr]", out.stdout)

    def test_front_matter_is_not_checked(self):
        text = "---\ndescription: The class serves as a base.\n---\n\n" + CLEAN
        out = self.run_check(self.write("a.md", text))
        self.assertEqual(out.returncode, 0, out.stdout)


@unittest.skipIf(os.name == "nt", "the fake runtime is a Python script with a shebang")
class RuntimeTest(unittest.TestCase):
    """check.py with a fake parser runtime: the four paths in, one object of findings per text out."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        self.env = {**os.environ, "XDG_DATA_HOME": str(self.dir / "data"), "XDG_CONFIG_HOME": str(self.dir / "config")}

    def install(self, body):
        root = self.dir / "data" / "skinsuit" / "parser"
        runtime = root / "runtime" / "ab" / "skinsuit-parser"
        runtime.parent.mkdir(parents=True)
        runtime.write_text(f"#!{sys.executable}\nimport json, sys\nlogic, model, src, out = sys.argv[1:]\n{body}\n")
        runtime.chmod(0o755)
        (root / "installed.json").write_text(json.dumps({"runtime": "ab", "model": "cd"}))

    def check(self, text, *args):
        draft = self.dir / "draft.md"
        draft.write_text(text, encoding="utf-8")
        return subprocess.run([sys.executable, str(CHECK), *args, str(draft)], capture_output=True, text=True, env=self.env)

    def test_findings_map_back_to_the_line_of_their_section(self):
        self.install(
            "texts = json.load(open(src))\n"
            "assert logic.endswith('scripts') and model.endswith('cd') and len(texts) == 2, texts\n"
            "empty = {'noun-stack': [], 'dropped-that': [], 'inanimate-subject': [], 'long-gaps': []}\n"
            "json.dump([empty, {**empty, 'noun-stack': ['backup file\\npath list']}], open(out, 'w'))"
        )
        out = self.check("# One\n\nThe script reads the file.\n\n# Two\n\nThe path is long.\n")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("draft.md:5 noun-stack: backup file path list", out.stdout)
        self.assertIn("1 parser hits", out.stdout)

    def test_no_runtime_starts_without_units_or_families(self):
        self.install("sys.exit('started')")
        self.assertEqual(check.parser_hits([], ["noun-stack"], check.parser_parts.parts()), ([], 0))
        self.assertEqual(check.parser_hits([("a.md", 1, "Text.")], [], check.parser_parts.parts()), ([], 1))

    def test_a_failed_runtime_fails_check_with_its_stderr(self):
        self.install("sys.exit('the model is missing')")
        out = self.check(CLEAN)
        self.assertEqual(out.returncode, 2)
        self.assertIn("the model is missing", out.stderr)

    def test_the_parser_runs_when_english_has_the_top_score(self):
        self.install("sys.exit('started')")
        inline = "An inline comment is a comment on the same line as a statement."
        out = self.check(inline + "\n")
        self.assertEqual(out.returncode, 2)
        self.assertIn("started", out.stderr)
        out = self.check("Система читает файл и сохраняет результат, потому что это важно для всех пользователей.\n")
        self.assertEqual(out.returncode, 0, out.stderr)


if __name__ == "__main__":
    unittest.main()
