import importlib.util
import io
import json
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

    def test_answer_with_no_language_gets_the_bans_of_its_case(self):
        french = {**CASE, "input": "Un utilisateur écrit dans le chat que sa tâche ne se lance pas, "
                                   "et il demande pourquoi elle ne tourne pas la nuit."}
        _, in_french = run.checks("Ok.", french, SETTINGS)
        _, in_any = run.checks("Ok.", CASE, SETTINGS)
        self.assertNotIn("ban:copula-substitute", in_french)
        self.assertIn("ban:copula-substitute", in_any)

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

    def table(self, rows, judge, spec=SPEC):
        with mock.patch.object(run, "parser_hits", return_value={}):
            return run.metrics(rows, spec, SETTINGS, judge)

    @staticmethod
    def pooled(rates):
        """A pooled table from {arm: {model: pass rate of the metric m}}."""
        return {(arm, model, "m"): [rate, 100] for arm, of_model in rates.items() for model, rate in of_model.items()}

    def verdict(self, short, extra=None):
        rates = {"current": {"a": 90, "b": 90}, "current-b": {"a": 88, "b": 91}, "short": short}
        pooled = {**self.pooled(rates), **(extra or {})}
        return run.aa_check(pooled, "current", ["current-b"])

    def test_aa_gaps_are_measured(self):
        noise, _ = self.verdict({"a": 90, "b": 90})
        self.assertEqual(noise["current-b"], (0.5, "a", 2.0))

    def test_candidate_at_the_margins_passes(self):
        self.assertEqual(self.verdict({"a": 87, "b": 93})[1]["short"], (0.0, "a", 3.0, True))
        self.assertEqual(self.verdict({"a": 89, "b": 89})[1]["short"], (1.0, "a", 1.0, True))

    def test_mean_gap_over_the_margin_fails(self):
        self.assertEqual(self.verdict({"a": 88, "b": 89})[1]["short"], (1.5, "a", 2.0, False))

    def test_one_model_over_the_margin_fails(self):
        self.assertEqual(self.verdict({"a": 86, "b": 94})[1]["short"], (0.0, "a", 4.0, False))

    def test_metric_of_one_arm_only_is_left_out(self):
        result = self.verdict({"a": 89, "b": 89}, {("short", "a", "x"): [100, 100], ("short", "b", "x"): [100, 100]})
        self.assertEqual(result[1]["short"], (1.0, "a", 1.0, True))

    def test_language_comes_from_the_case_input(self):
        french = {"id": "B09", **CASE, "input": "Un utilisateur écrit dans le chat que sa tâche ne se lance pas, "
                                                "et il demande pourquoi elle ne tourne pas la nuit."}
        rows = [{**r, "case": "B09"} for r in self.rows()]
        table = self.table(rows, "vendor", {"cases": [french], "rubric": SPEC["rubric"]})
        self.assertEqual({language for _, _, language, _ in table}, {"fr"})

    def test_counted_judge_is_the_arbiter_for_codex_and_the_vendor_for_claude(self):
        rows = self.rows(2) + [{**r, "model": "claude:m"} for r in self.rows(2)]
        pooled = run.pool(self.table(rows, "counted"), {None})
        self.assertEqual(pooled[("short", "codex:m", "judge:facts-only")], [2, 2])
        self.assertEqual(pooled[("short", "claude:m", "judge:facts-only")], [0, 2])

    def test_failed_candidate_exits_1(self):
        rows = self.rows() + [{**r, "arm": "current-b"} for r in self.rows() if r["arm"] == "current"]
        with mock.patch.object(run, "parser_hits", return_value={}), mock.patch("sys.stdout", new=io.StringIO()) as out:
            code = run.report(rows, SPEC, SETTINGS, "current", ["current-b"], "vendor")
        self.assertEqual(code, 1)
        self.assertIn("FAIL short", out.getvalue())
        self.assertIn("margins 1.0 on the mean gap, 3.0 on one model", out.getvalue())

    def test_aa_arm_over_a_margin_exits_1(self):
        rows = self.rows() + [{**r, "arm": "current-b", "judges": {"vendor": {"by": "vibe:j", "items": {"facts-only": False}},
                                                                    "arbiter": r["judges"]["arbiter"]}}
                              for r in self.rows() if r["arm"] == "current"]
        rows = [r for r in rows if r["arm"] != "short"]
        with mock.patch.object(run, "parser_hits", return_value={}), mock.patch("sys.stdout", new=io.StringIO()) as out:
            code = run.report(rows, SPEC, SETTINGS, "current", ["current-b"], "vendor")
        self.assertEqual(code, 1)
        self.assertIn("not repeatable", out.getvalue())

    def report_command(self, *args):
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows()))
            return evals("report", tmp, *args)

    def test_missing_aa_arm_is_refused(self):
        result = self.report_command("--aa", "current-b")
        self.assertEqual(result.returncode, 2)
        self.assertIn("the arm current-b has no rows", result.stderr)

    def test_base_as_aa_arm_is_refused(self):
        result = self.report_command("--aa", "current")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--aa current is the base arm", result.stderr)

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
    def test_work_is_shuffled_across_arms(self):
        arms = [(name, "SKILL", False) for name in ("a", "b", "c", "d")]
        order = []
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "make_homes"), \
                mock.patch.object(run, "one", side_effect=lambda key, *rest: order.append(key[0]) or {"seconds": 0}), \
                mock.patch("sys.stdout", new=io.StringIO()):
            run.behavioral(SPEC, arms, ["codex:m"], 8, [], pathlib.Path(tmp), 1)
        self.assertEqual(sorted(order), sorted("abcd" * 8))
        self.assertNotEqual(order, sorted(order))

    def test_refuses_in_ci(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = evals("behavioral", "--out", tmp, env={**os.environ, "CI": "true"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("do not run in CI", result.stderr)


if __name__ == "__main__":
    unittest.main()
