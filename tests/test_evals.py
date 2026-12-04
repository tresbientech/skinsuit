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
        self.assertIn("7/7 checks pass", result.stdout)

    def test_broken_skill_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = pathlib.Path(tmp)
            shutil.copytree(ROOT / "skills", copy / "skills")
            shutil.copytree(ROOT / "evals", copy / "evals")
            skill = copy / "skills" / "skinsuit" / "SKILL.md"
            text = skill.read_text(encoding="utf-8")
            skill.write_text(text.replace("references/writing.md", "references/rules.md").replace("name: skinsuit", "name: other"), encoding="utf-8")
            result = evals("static", script=copy / "evals" / "run.py")
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL S02", result.stdout)
        self.assertIn("FAIL S12", result.stdout)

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
        self.assertFalse(result["marker:en:copula-substitute"])

    def test_a_fact_matches_whole_words_with_endings_and_units(self):
        for answer, fact, found in (("Two content types share it.", "content type", True),
                                    ("It times out after 20s.", "20", True),
                                    ("It blocks the installer.", "block", True),
                                    ("It broke in 2020.", "20", False),
                                    ("The files are different.", "diff", False)):
            with self.subTest(answer=answer, fact=fact):
                _, result = run.checks(answer, {**CASE, "facts": [[fact]]}, SETTINGS)
                self.assertEqual(result["facts"], found)

    def test_long_sentence_breaks_the_cap(self):
        long = "The cache key of the block varies by role " + "and by page " * 10 + "now."
        _, result = run.checks(long, CASE, SETTINGS)
        self.assertFalse(result["cap:sentence"])
        self.assertTrue(result["cap:block"])

    def test_answer_with_no_language_gets_the_markers_of_its_case(self):
        french = {**CASE, "input": "Un utilisateur écrit dans le chat que sa tâche ne se lance pas, "
                                   "et il demande pourquoi elle ne tourne pas la nuit."}
        _, in_french = run.checks("Ok.", french, SETTINGS)
        _, in_any = run.checks("Ok.", CASE, SETTINGS)
        self.assertNotIn("marker:en:copula-substitute", in_french)
        self.assertIn("marker:fr:copula-substitute", in_french)
        self.assertIn("marker:en:copula-substitute", in_any)
        self.assertIn("marker:fr:copula-substitute", in_any)

    def test_a_dash_fails_the_metric_of_each_language_when_the_language_is_unknown(self):
        _, result = run.checks("Pushed \u2014 CI is green.", CASE, SETTINGS)
        self.assertFalse(result["marker:en:em-dash"])
        self.assertFalse(result["marker:fr:em-dash"])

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
            return run.tabulate(rows, run.score_rows(rows, spec, SETTINGS, judge), run.case_languages(spec, SETTINGS))

    @staticmethod
    def pooled(rates):
        """A pooled table from {arm: {model: pass rate of the metric m}}."""
        return {(arm, model, "m"): [rate, 100] for arm, of_model in rates.items() for model, rate in of_model.items()}

    def gaps(self, short, extra=None):
        rates = {"current": {"a": 90, "b": 90}, "current-b": {"a": 88, "b": 91}, "short": short}
        pooled = {**self.pooled(rates), **(extra or {})}
        return run.aa_check(pooled, "current", ["current-b"])

    def test_aa_gaps_are_measured(self):
        noise, _ = self.gaps({"a": 90, "b": 90})
        self.assertEqual(noise["current-b"], (0.5, {"a": 2.0, "b": -1.0}))

    def test_candidate_gains_offset_losses(self):
        self.assertEqual(self.gaps({"a": 90, "b": 94})[1]["short"], (-2.0, {"a": 0.0, "b": -4.0}))

    def test_metric_of_one_arm_only_is_left_out(self):
        result = self.gaps({"a": 89, "b": 89}, {("short", "a", "x"): [100, 100], ("short", "b", "x"): [100, 100]})
        self.assertEqual(result[1]["short"], (1.0, {"a": 1.0, "b": 1.0}))

    @staticmethod
    def drawn(fails_on):
        """The bootstrap of arm short against current: 4 cases, 2 runs, and short fails on the cases of fails_on."""
        rows, scored = [], []
        for arm in ("current", "short"):
            for case in ("c1", "c2", "c3", "c4"):
                for n in (1, 2):
                    rows.append({"arm": arm, "model": "codex:m", "case": case, "run": n})
                    scored.append({"m": (int(not (arm == "short" and case in fails_on)), 1)})
        return run.bootstrap(rows, scored, dict.fromkeys(("c1", "c2", "c3", "c4"), None), {None}, "current")

    def test_intervals_repeat_and_follow_the_cases(self):
        draws = self.drawn({"c1"})
        self.assertEqual(draws, self.drawn({"c1"}))
        self.assertEqual(len(draws["short"][0]), run.DRAWS)
        low, high = run.interval(draws["short"][1]["codex:m"])
        self.assertEqual(low, 0)
        self.assertGreater(high, 25)

    def test_verdict_is_undecided_when_an_interval_crosses_a_margin(self):
        wide = {"codex:m": (0.0, 5.0)}
        self.assertEqual(run.candidate_verdict((0.0, 0.8), {"codex:m": (0.0, 2.9)}), "PASS")
        self.assertEqual(run.candidate_verdict((0.0, 1.5), {"codex:m": (0.0, 2.9)}), "UNDECIDED")
        self.assertEqual(run.candidate_verdict((0.0, 0.8), wide), "UNDECIDED")
        self.assertEqual(run.candidate_verdict((1.2, 2.0), {"codex:m": (0.0, 2.9)}), "FAIL")
        self.assertEqual(run.candidate_verdict((0.0, 0.8), {"codex:m": (3.5, 5.0)}), "FAIL")

    def test_aa_verdict_checks_both_sides_of_the_margins(self):
        within = {"codex:m": (-2.0, 2.0)}
        self.assertEqual(run.aa_verdict((-0.5, 0.5), within), "PASS")
        self.assertEqual(run.aa_verdict((-1.5, 0.5), within), "UNDECIDED")
        self.assertEqual(run.aa_verdict((-2.5, -1.5), within), "NOT REPEATABLE")
        self.assertEqual(run.aa_verdict((-0.5, 0.5), {"codex:m": (-6.0, -3.5)}), "NOT REPEATABLE")

    def test_largest_fall_is_printed_per_arm(self):
        rows = self.rows() + [{**r, "arm": "current-b"} for r in self.rows() if r["arm"] == "current"]
        with mock.patch.object(run, "parser_hits", return_value={}), mock.patch("sys.stdout", new=io.StringIO()) as out:
            run.report(rows, SPEC, SETTINGS, "current", ["current-b"], "vendor")
        self.assertIn("Largest fall against current: judge:facts-only on codex:m, from 100 to 0", out.getvalue())

    def test_language_comes_from_the_case_input(self):
        french = {"id": "B09", **CASE, "input": "Un utilisateur écrit dans le chat que sa tâche ne se lance pas, "
                                                "et il demande pourquoi elle ne tourne pas la nuit."}
        rows = [{**r, "case": "B09"} for r in self.rows()]
        table = self.table(rows, "vendor", {"cases": [french], "rubric": SPEC["rubric"]})
        self.assertEqual({language for _, _, language, _ in table}, {"fr"})

    def test_both_judges_count_each_verdict_as_half(self):
        pooled = run.pool(self.table(self.rows(2), "both"), {None})
        self.assertEqual(pooled[("short", "codex:m", "judge:facts-only")], [2, 4])
        self.assertEqual(pooled[("current", "codex:m", "judge:facts-only")], [4, 4])

    def test_one_judge_counts_alone(self):
        pooled = run.pool(self.table(self.rows(2), "vendor"), {None})
        self.assertEqual(pooled[("short", "codex:m", "judge:facts-only")], [0, 2])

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

    def refusal(self, rows, *args, parts=object()):
        with tempfile.TemporaryDirectory() as tmp:
            (pathlib.Path(tmp) / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            with mock.patch.object(run.parser_parts, "parts", return_value=parts), \
                    mock.patch("sys.argv", ["run.py", "report", tmp, *args]), \
                    mock.patch("sys.stderr", new=io.StringIO()) as err, self.assertRaises(SystemExit) as raised:
                run.main()
        self.assertEqual(raised.exception.code, 2)
        return err.getvalue()

    def full(self):
        return self.rows(2) + [{**r, "arm": "current-b"} for r in self.rows(2) if r["arm"] == "current"]

    def test_cell_with_a_missing_row_is_refused(self):
        rows = self.full() + [{**r, "model": "codex:n"} for r in self.full()]
        rows = [r for r in rows if not (r["arm"] == "short" and r["model"] == "codex:n" and r["run"] == 1)]
        self.assertIn("short on codex:n lacks 1 of 2 rows", self.refusal(rows, "--aa", "current-b"))

    def test_arm_without_a_whole_model_is_refused(self):
        rows = self.full() + [{**r, "model": "codex:n"} for r in self.full() if r["arm"] != "short"]
        self.assertIn("short on codex:n lacks 2 of 2 rows", self.refusal(rows, "--aa", "current-b"))

    def test_arm_without_a_whole_case_is_refused(self):
        rows = self.full() + [{**r, "case": "B02"} for r in self.full() if r["arm"] != "short"]
        self.assertIn("short on codex:m lacks 2 of 4 rows", self.refusal(rows, "--aa", "current-b"))

    def test_cell_with_a_duplicate_row_is_refused(self):
        rows = self.full() + [self.rows()[0]]
        self.assertIn("current on codex:m has 1 duplicate rows", self.refusal(rows, "--aa", "current-b"))

    def test_report_without_the_parser_is_refused(self):
        self.assertIn("the parser is not installed", self.refusal(self.full(), "--aa", "current-b", parts=None))

    def test_agreement_counts_items(self):
        self.assertIn("claude:opus agrees with vibe:j on 50% of 2 items", run.agreement(self.rows()))


class LabelTest(unittest.TestCase):
    @staticmethod
    def rows():
        def row(n, vendor, arbiter):
            return {"arm": "a", "model": "codex:m", "case": "B01", "run": n, "answer": f"Answer {n}.",
                    "judges": {"vendor": {"by": "vibe:j", "items": {"facts-only": vendor}},
                               "arbiter": {"by": "claude:k", "items": {"facts-only": arbiter}}}}
        return [row(n, True, n % 2 == 0) for n in range(30)]

    def test_sample_takes_as_many_disagreements_as_agreements(self):
        picked = run.label_sample(self.rows(), "facts-only", {"B01": SPEC["cases"][0]})
        self.assertEqual(len(picked), 2 * run.LABELS_PER_SIDE)
        same = [r["judges"]["vendor"]["items"]["facts-only"] == r["judges"]["arbiter"]["items"]["facts-only"] for r in picked]
        self.assertEqual(same.count(True), run.LABELS_PER_SIDE)
        self.assertEqual(picked, run.label_sample(self.rows(), "facts-only", {"B01": SPEC["cases"][0]}))

    def test_labels_resume_and_count_the_matches_of_each_judge(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, path = pathlib.Path(tmp) / "round", pathlib.Path(tmp) / "labels.jsonl"
            out.mkdir()
            (out / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in self.rows()))
            replies = iter(["maybe", "y", "y", "q"])
            with mock.patch("sys.stdout", new=io.StringIO()) as shown:
                run.label([out], ["facts-only"], SPEC, path, read=lambda _: next(replies))
            self.assertNotIn("codex:m", shown.getvalue())
            self.assertEqual(len(run.read_rows(path)), 2)
            with mock.patch("sys.stdout", new=io.StringIO()):
                lines = run.label([out], ["facts-only"], SPEC, path, read=lambda _: "n")
        # Two y on disagreements, where only the vendor says True, then n on the other 18.
        self.assertEqual(lines, ["facts-only                 claude:k                     matches 8 of 20 labels",
                                 "facts-only                 vibe:j                       matches 2 of 20 labels"])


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
        self.assertIn("references/writing.md", skill)


class GateTest(unittest.TestCase):
    def test_markers_hit_without_the_parser(self):
        gate = run.Gate({**SETTINGS, "parser": []})
        families = [h["family"] for h in gate.hits(TELL)]
        self.assertIn("copula-substitute [en]", families)
        self.assertIn("banned-vocab [en]", families)

    def test_one_sends_the_hits_back(self):
        gate = run.Gate({**SETTINGS, "parser": []})
        answers = iter([TELL, "The cache is a guard."])
        prompts = []

        def ask(spec, text, homes):
            prompts.append(text)
            return next(answers)

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "ask", ask), \
                mock.patch.object(run, "judge", return_value={"facts-only": True}):
            row = run.one(("current+gate", "codex:m", "B01", 1), SPEC["cases"][0], "SKILL", gate,
                          ["vendor"], SPEC["rubric"], {}, pathlib.Path(tmp) / "answers.jsonl", None, "codex 1.0")
        self.assertEqual((row["first"], row["answer"]), (TELL, "The cache is a guard."))
        self.assertIn("copula-substitute [en]", prompts[1])
        self.assertIn(f"<reply>\n{TELL}\n</reply>", prompts[1])


class BehavioralTest(unittest.TestCase):
    def test_work_is_shuffled_across_arms(self):
        arms = [(name, "SKILL", False) for name in ("a", "b", "c", "d")]
        order = []
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "make_homes"), \
                mock.patch.object(run, "cli_version", return_value="codex 1.0"), mock.patch.object(run, "one", side_effect=lambda key, *rest: order.append(key[0]) or {"seconds": 0}), \
                mock.patch("sys.stdout", new=io.StringIO()):
            run.behavioral(SPEC, arms, ["codex:m"], 8, [], pathlib.Path(tmp), 1)
        self.assertEqual(sorted(order), sorted("abcd" * 8))
        self.assertNotEqual(order, sorted(order))

    def test_judge_failure_keeps_the_answer_for_the_next_call(self):
        arms, calls = [("a", "SKILL", False)], []

        def ask(spec, text, homes):
            calls.append(text)
            return "The cache is a guard."

        def judges(fails):
            def judge(spec, case, answer, rubric, homes):
                if fails:
                    raise ValueError("no verdict")
                return {"facts-only": True}
            return judge

        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(run, "make_homes"), \
                mock.patch.object(run, "cli_version", return_value="codex 1.0"), \
                mock.patch.object(run, "ask", ask), mock.patch("sys.stdout", new=io.StringIO()), \
                mock.patch("sys.stderr", new=io.StringIO()):
            out = pathlib.Path(tmp)
            with mock.patch.object(run, "judge", judges(True)):
                self.assertEqual(run.behavioral(SPEC, arms, ["codex:m"], 1, ["vendor"], out, 1), 1)
            self.assertFalse((out / "results.jsonl").read_text())
            saved = json.loads((out / "answers.jsonl").read_text())
            self.assertEqual((saved["arm"], saved["model"], saved["case"], saved["run"], saved["answer"]),
                             ("a", "codex:m", "B01", 1, "The cache is a guard."))
            with mock.patch.object(run, "judge", judges(False)):
                self.assertEqual(run.behavioral(SPEC, arms, ["codex:m"], 1, ["vendor"], out, 1), 0)
            row = json.loads((out / "results.jsonl").read_text())
            self.assertEqual(row["answer"], "The cache is a guard.")
            self.assertEqual({name: row[name] for name in ("time", "cli", "skill")},
                             {name: saved[name] for name in ("time", "cli", "skill")})
            self.assertEqual((row["cli"], row["skill"]), ("codex 1.0", run.hashlib.sha256(b"SKILL").hexdigest()))
        self.assertEqual(len(calls), 1)

    def test_every_arm_is_told_that_it_has_no_tools(self):
        self.assertIn(run.NO_COMMANDS, run.prompt(SPEC["cases"][0], None))
        self.assertIn(run.NO_COMMANDS, run.prompt(SPEC["cases"][0], "SKILL"))
        self.assertTrue(run.prompt(SPEC["cases"][0], None).endswith(CASE["input"]))

    def test_cli_gets_a_clean_environment(self):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(kwargs["env"])
            return subprocess.CompletedProcess(cmd, 0, "ok", "")

        environment = {"PATH": "/bin", "HOME": "/home/x", "MISTRAL_API_KEY": "k", "CLAUDE_EFFORT": "high", "OTHER": "1"}
        with mock.patch.dict(os.environ, environment, clear=True), mock.patch.object(run.subprocess, "run", fake):
            run.run_cli(["x"], "", ".", {"HOME": "/tmp/h"})
        self.assertEqual(seen, {"PATH": "/bin", "HOME": "/tmp/h", "MISTRAL_API_KEY": "k"})

    def test_vibe_runs_without_tools_in_its_own_home(self):
        with mock.patch.object(run, "run_cli", return_value="ok") as cli:
            run.ask("vibe:m", "text", {"vibe": pathlib.Path("/tmp/vh")})
        cmd, _, _, env = cli.call_args.args
        self.assertEqual(cmd[cmd.index("--enabled-tools") + 1], run.VIBE_NO_TOOLS)
        self.assertEqual(env, {"VIBE_HOME": "/tmp/vh", "HOME": "/tmp/vh"})

    def test_refuses_in_ci(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = evals("behavioral", "--out", tmp, env={**os.environ, "CI": "true"})
        self.assertEqual(result.returncode, 2)
        self.assertIn("do not run in CI", result.stderr)


if __name__ == "__main__":
    unittest.main()
