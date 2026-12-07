import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEV_ONLY = ("tests", "evals", ".github", "docs", "CONTEXT.md", "CONTRIBUTING.md", "scripts")
# A link to the branch dev reaches the files that main lacks.
DEV_LINK = re.compile(r"https://github\.com/tresbientech/skinsuit/(?:blob|tree)/dev/\S+")
DEV_NAME = re.compile(r"evals/|compile_digest|CONTEXT\.md|CONTRIBUTING\.md|tests/test_|discover -s tests|\.github/")


class ShipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = pathlib.Path(tmp.name)
        cls.copy = cls.tmp / "main"
        subprocess.run([sys.executable, str(ROOT / "scripts" / "ship.py"), str(cls.copy)], check=True)
        cls.text = cls.tmp / "text"
        subprocess.run([sys.executable, str(ROOT / "scripts" / "ship.py"), str(cls.text), "--main"], check=True)

    def test_copy_has_no_dev_file(self):
        for name in DEV_ONLY:
            self.assertFalse((self.copy / name).exists(), name)

    def test_main_copy_has_the_text_files_and_no_script(self):
        self.assertEqual(sorted(p for p in self.text.rglob("*.py")), [])
        self.assertTrue((self.text / "skills" / "skinsuit" / "SKILL.md").is_file())
        self.assertTrue((self.text / "skills" / "skinsuit" / "scripts" / "stopwords" / "en.txt").is_file())
        self.assertTrue((self.copy / "skills" / "skinsuit" / "scripts" / "hook.py").is_file())
        self.assertTrue((self.copy / "skills" / "skinsuit" / "scripts" / "antigravity.py").is_file())
        for tree in (self.text, self.copy):
            self.assertTrue((tree / ".antigravity-plugin" / "plugin.json").is_file())
            self.assertTrue((tree / "assets" / "icon.png").is_file())
            self.assertTrue((tree / "hooks.json").is_file())
            for lang in ("en", "fr"):
                self.assertTrue((tree / "skills" / "skinsuit" / "scripts" / "markers" / lang / "em-dash.txt").is_file())

    def test_the_stopword_files_and_their_license_ship(self):
        for tree in (self.text, self.copy):
            folder = tree / "skills" / "skinsuit" / "scripts" / "stopwords"
            self.assertEqual(len(list(folder.glob("*.txt"))), 58)
            self.assertTrue((folder / "LICENSE").is_file())

    def test_the_license_of_an_imported_source_ships(self):
        for tree in (self.text, self.copy):
            for source in ("slopmarkers", "vale-proselint", "vale-joblint", "vale-google"):
                self.assertTrue((tree / "skills" / "skinsuit" / "scripts" / "markers" / "LICENSES" / f"{source}.txt").is_file())

    def test_manifest_paths_exist_in_the_copy(self):
        codex = json.loads((self.copy / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        claude = json.loads((self.copy / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        gemini = json.loads((self.copy / "gemini-extension.json").read_text(encoding="utf-8"))
        antigravity = json.loads((self.copy / ".antigravity-plugin" / "plugin.json").read_text(encoding="utf-8"))
        for path in (codex["skills"], codex["hooks"], claude["icon"], gemini["contextFileName"], antigravity["logo"], "hooks.json"):
            self.assertTrue((self.copy / path).exists(), path)

    def test_session_start_prints_the_digest(self):
        work = self.tmp / "session"
        lock = work / "data" / "skinsuit" / "parser" / "fetch.lock"
        lock.parent.mkdir(parents=True)
        lock.touch()  # a fresh lock stands for a running fetch, so that the hook starts none
        env = {**os.environ, "XDG_STATE_HOME": str(work / "state"), "XDG_CONFIG_HOME": str(work / "config"),
               "XDG_DATA_HOME": str(work / "data")}
        payload = {"session_id": "ship-test", "source": "startup", "cwd": str(work)}
        out = subprocess.run([sys.executable, str(self.copy / "skills" / "skinsuit" / "scripts" / "hook.py"),
                              "claude", "session-start"], input=json.dumps(payload), capture_output=True,
                             text=True, env=env, cwd=work, check=True)
        context = json.loads(out.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn((self.copy / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8"), context)

    def test_antigravity_session_start_prints_the_digest(self):
        work = self.tmp / "antigravity-session"
        lock = work / "data" / "skinsuit" / "parser" / "fetch.lock"
        lock.parent.mkdir(parents=True)
        lock.touch()  # a fresh lock stands for a running fetch, so that the hook starts none
        env = {**os.environ, "XDG_STATE_HOME": str(work / "state"), "XDG_CONFIG_HOME": str(work / "config"),
               "XDG_DATA_HOME": str(work / "data")}
        payload = {"conversationId": "ship-ag-test", "cwd": str(work)}
        out = subprocess.run([sys.executable, str(self.copy / "skills" / "skinsuit" / "scripts" / "hook.py"),
                              "antigravity", "session-start"], input=json.dumps(payload), capture_output=True,
                             text=True, env=env, cwd=self.copy, check=True)
        context = json.loads(out.stdout)["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn((self.copy / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8"), context)

    def test_check_finds_a_marker_in_the_copy(self):
        work = self.tmp / "check"
        work.mkdir()
        draft = work / "draft.md"
        draft.write_text("# Title\n\nThe class serves as a base.\n", encoding="utf-8")
        env = {**os.environ, "XDG_DATA_HOME": str(work / "data"), "XDG_CONFIG_HOME": str(work / "config")}
        out = subprocess.run([sys.executable, str(self.copy / "skills" / "skinsuit" / "scripts" / "check.py"),
                              str(draft)], capture_output=True, text=True, env=env, cwd=work)
        self.assertEqual(out.returncode, 1, out.stderr)
        self.assertIn("copula-substitute", out.stdout)

    def test_no_shipped_file_names_a_dev_file(self):
        for path in self.copy.rglob("*"):
            if path.suffix not in (".md", ".py", ".json", ".txt"):
                continue
            text = DEV_LINK.sub("", path.read_text(encoding="utf-8"))
            for number, line in enumerate(text.splitlines(), 1):
                self.assertIsNone(DEV_NAME.search(line), f"{path.relative_to(self.copy)}:{number}: {line}")


if __name__ == "__main__":
    unittest.main()
