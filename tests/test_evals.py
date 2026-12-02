import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "evals" / "run.py"
spec = importlib.util.spec_from_file_location("run", RUN)
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)

CASE = {"input": "Write the comment.", "facts": [["role"], ["cache"]], "forbidden": ["thanks"], "surface": "written",
        "rubric": ["facts-only"]}
TELL = "The cache of the block serves as a robust guard, and it is the role of the user that the key has in it."
SPEC = {"cases": [{"id": "B01", **CASE}], "rubric": {"facts-only": "Facts only?"}}
SETTINGS = run.config.load(run.EVALS)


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


class ChecksTest(unittest.TestCase):
    def test_plain_answer_passes(self):
        _, result = run.checks("The cache key now varies by role.", CASE, SETTINGS)
        self.assertTrue(all(result.values()), result)

    def test_tells_and_gaps_fail(self):
        _, result = run.checks("Thanks! The fix serves as a robust guard.", CASE, SETTINGS)
        self.assertFalse(result["facts"])
        self.assertFalse(result["forbidden"])
        self.assertFalse(result["ban:copula-substitute"])

    def test_long_sentence_breaks_the_cap(self):
        long = "The cache key of the block varies by role " + "and by page " * 10 + "now."
        _, result = run.checks(long, CASE, SETTINGS)
        self.assertFalse(result["cap:sentence"])
        self.assertTrue(result["cap:block"])

    def test_chat_reply_has_no_caps(self):
        _, result = run.checks("The role is part of the cache key.", {**CASE, "surface": "chat"}, SETTINGS)
        self.assertNotIn("cap:sentence", result)


class VerdictTest(unittest.TestCase):
    items = {"a": "?", "b": "?"}

    def test_json_in_prose_counts(self):
        self.assertEqual(run.verdict('Here: {"a": true, "b": false}', self.items), {"a": True, "b": False})

    def test_missing_item_fails(self):
        with self.assertRaises(ValueError):
            run.verdict('{"a": true}', self.items)

    def test_string_value_fails(self):
        with self.assertRaises(ValueError):
            run.verdict('{"a": "yes", "b": true}', self.items)


class ReportTest(unittest.TestCase):
    @staticmethod
    def rows(runs=1):
        def row(arm, judged, n):
            return {"arm": arm, "model": "codex:m", "case": "B01", "run": n, "answer": "The role is in the cache key.",
                    "judges": {"vendor": {"by": "vibe:j", "items": {"facts-only": judged}},
                               "arbiter": {"by": "claude:opus", "items": {"facts-only": True}}}}
        return [row(arm, judged, n) for arm, judged in (("current", True), ("short", False)) for n in range(runs)]

    def table(self, judge, runs):
        with mock.patch.object(run, "parser_hits", return_value={}):
            return run.metrics(self.rows(runs), SPEC, SETTINGS, judge)

    def test_drop_on_enough_answers_is_listed(self):
        lost = run.drops(self.table("vendor", 10), "current")
        self.assertEqual([(a, m) for a, m, *_ in lost], [("short", "judge:facts-only")])

    def test_one_failed_answer_is_no_drop(self):
        self.assertEqual(run.drops(self.table("vendor", 1), "current"), [])

    def test_arbiter_sees_no_drop(self):
        self.assertEqual(run.drops(self.table("arbiter", 10), "current"), [])

    def test_counted_judge_is_the_arbiter_for_codex_and_the_vendor_for_claude(self):
        self.assertEqual(run.drops(self.table("counted", 10), "current"), [])
        rows = [{**r, "model": "claude:m"} for r in self.rows(10)]
        with mock.patch.object(run, "parser_hits", return_value={}):
            table = run.metrics(rows, SPEC, SETTINGS, "counted")
        self.assertEqual([(a, m) for a, m, *_ in run.drops(table, "current")], [("short", "judge:facts-only")])

    def test_fisher_matches_known_values(self):
        self.assertEqual(run.fisher_lower([20, 20], [20, 20]), 1.0)
        self.assertLess(run.fisher_lower([10, 20], [20, 20]), 0.001)
        self.assertGreater(run.fisher_lower([18, 20], [20, 20]), 0.05)

    def test_agreement_counts_items(self):
        self.assertIn("claude:opus agrees with vibe:j on 50% of 2 items", run.agreement(self.rows()))


class ArgumentsTest(unittest.TestCase):
    def test_model_needs_a_known_runner(self):
        self.assertEqual(run.model_spec("vibe:devstral-small"), "vibe:devstral-small")
        with self.assertRaises(run.argparse.ArgumentTypeError):
            run.model_spec("ollama:llama")

    def test_none_arm_has_no_skill(self):
        self.assertEqual(run.arm_text("none"), ("none", None, False))
        self.assertEqual(run.arm_text("current")[0], "current")

    def test_gate_suffix_names_a_gated_arm(self):
        name, skill, gated = run.arm_text("current+gate")
        self.assertEqual((name, gated), ("current+gate", True))
        self.assertIn("## Base rules", skill)


class GateTest(unittest.TestCase):
    def test_bans_hit_without_the_parser(self):
        gate = run.Gate({**SETTINGS, "parser": []})
        families = [h["family"] for h in gate.hits(TELL)]
        self.assertIn("copula-substitute", families)
        self.assertIn("banned-vocab", families)

    def test_one_sends_the_hits_back(self):
        gate = run.Gate({**SETTINGS, "parser": []})
        answers = iter([TELL, "The cache is a guard."])
        prompts = []

        def ask(spec, text, homes):
            prompts.append(text)
            return next(answers)

        with mock.patch.object(run, "ask", ask), mock.patch.object(run, "judge", return_value={"facts-only": True}):
            row = run.one(("current+gate", "codex:m", "B01", 1), SPEC["cases"][0], "SKILL", gate,
                          ["vendor"], SPEC["rubric"], {})
        self.assertEqual((row["first"], row["answer"]), (TELL, "The cache is a guard."))
        self.assertIn("copula-substitute", prompts[1])
        self.assertIn(f"<reply>\n{TELL}\n</reply>", prompts[1])


class BehavioralTest(unittest.TestCase):
    def test_refuses_in_ci(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = evals("behavioral", "--out", tmp, env={**os.environ, "CI": "true"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("do not run in CI", result.stderr)


if __name__ == "__main__":
    unittest.main()
