import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "evals" / "run.py"
spec = importlib.util.spec_from_file_location("run", RUN)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

CASE = {"facts": [["role"], ["cache"]], "forbidden": ["thanks"]}


def evals(*args, env=None, script=RUN):
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, env=env)


class StaticTest(unittest.TestCase):
    def test_repo_passes(self):
        result = evals("static")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("11/11 checks pass", result.stdout)

    def test_broken_skill_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp)
            shutil.copytree(ROOT / "skills", copy / "skills")
            shutil.copytree(ROOT / "evals", copy / "evals")
            skill = copy / "skills" / "skinsuit" / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            skill.write_text(text.replace("## Base rules", "## Base").replace("name: skinsuit", "name: other"), encoding="utf-8")
            result = evals("static", script=copy / "evals" / "run.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL S02", result.stdout)
        self.assertIn("FAIL S03", result.stdout)

    def test_unquoted_colon_fails(self):
        text = "---\nname: skinsuit\ndescription: Use it: always\n---\n"
        self.assertIn("description needs quotes in strict YAML", run.frontmatter_problems(text, "skinsuit"))

    def test_quoted_colon_passes(self):
        text = '---\nname: skinsuit\ndescription: "Use it: always"\n---\n'
        self.assertEqual(run.frontmatter_problems(text, "skinsuit"), [])


class GradeTest(unittest.TestCase):
    def test_plain_answer_passes(self):
        self.assertEqual(run.grade("The cache key now varies by role.", CASE), [])

    def test_tells_and_gaps_fail(self):
        problems = run.grade("Thanks! The fix serves as a robust guard.", CASE)
        self.assertIn("missing fact: one of ['role']", problems)
        self.assertIn("forbidden: thanks", problems)
        self.assertTrue(any(p.startswith("copula-substitute") for p in problems), problems)


class BehavioralTest(unittest.TestCase):
    def test_refuses_in_ci(self):
        result = evals("behavioral", env={**os.environ, "CI": "true"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("do not run in CI", result.stderr)


if __name__ == "__main__":
    unittest.main()
