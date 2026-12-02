import contextlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
READING = ROOT / "evals" / "reading.py"
TEXTS = {"texts": [
    {"id": "t1", "arm": "plain", "question": "Which port?", "answers": ["5173"], "text": "The port is 5173."},
    {"id": "t1", "arm": "skinsuit", "question": "Which port?", "answers": ["5173"], "text": "Port 5173 is taken."},
    {"id": "t2", "arm": "plain", "question": "Which pid?", "answers": ["48211"], "text": "The pid is 48211."},
    {"id": "t2", "arm": "skinsuit", "question": "Which pid?", "answers": ["48211"], "text": "Process 48211 holds it."},
]}


class ReadingTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.texts = self.root / "texts.json"
        self.texts.write_text(json.dumps(TEXTS))
        self.session = self.root / "session.jsonl"

    def reading(self, *args, stdin="", env=None):
        return subprocess.run([sys.executable, str(READING), *args], input=stdin, capture_output=True, text=True, env=env or os.environ)

    def run_session(self, reader, seed, answers):
        stdin = "".join(f"\n{a}\n" for a in answers)
        result = self.reading("run", str(self.texts), "--out", str(self.session), "--reader", reader, "--seed", str(seed), stdin=stdin)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def records(self):
        return [json.loads(line) for line in self.session.read_text().splitlines()]

    def test_build_refuses_in_ci_without_a_model(self):
        bin_dir = self.root / "bin"
        bin_dir.mkdir()
        marker = self.root / "called"
        fake = bin_dir / "claude"
        fake.write_text(f"#!/bin/sh\ntouch {marker}\n")
        fake.chmod(0o755)
        env = {**os.environ, "CI": "true", "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
        result = self.reading("build", "--out", str(self.root / "out.json"), env=env)
        self.assertEqual(result.returncode, 2)
        self.assertFalse(marker.exists())

    def test_build_asks_the_model_each_task_in_both_arms(self):
        sys.path.insert(0, str(READING.parent))
        import reading
        calls = []
        with mock.patch.object(reading.run, "ask", lambda spec, text, homes: calls.append((spec, homes)) or "reply"), \
                contextlib.redirect_stdout(io.StringIO()):
            reading.build("claude:haiku", self.root / "out.json")
        texts = json.loads((self.root / "out.json").read_text())["texts"]
        self.assertEqual({spec for spec, _ in calls}, {"claude:haiku"})
        self.assertEqual(len(calls), len(texts))
        self.assertEqual({t["arm"] for t in texts}, {"plain", "skinsuit"})
        self.assertEqual({t["text"] for t in texts}, {"reply"})

    def test_run_records_one_answer_per_task_shown(self):
        result = self.run_session("ann", 0, ["5173", ""])
        records = self.records()
        self.assertEqual(sorted(r["task"] for r in records), ["t1", "t2"])
        self.assertEqual(sorted(r["arm"] for r in records), ["plain", "skinsuit"])
        for r in records:
            self.assertIsInstance(r["seconds"], float)
            self.assertIn("answer", r)
        self.assertNotIn("skinsuit", result.stdout)

    def test_next_seed_flips_the_arms(self):
        self.run_session("ann", 0, ["", ""])
        self.run_session("bob", 1, ["", ""])
        arms = {(r["reader"], r["task"]): r["arm"] for r in self.records()}
        self.assertNotEqual(arms[("ann", "t1")], arms[("bob", "t1")])

    def test_exact_answers_only(self):
        self.session.write_text("")
        self.run_session("ann", 0, ["port 5173", "48211."])
        by_task = {r["task"]: r["correct"] for r in self.records()}
        self.assertEqual(by_task, {"t1": False, "t2": True})

    def test_report(self):
        self.session.write_text("\n".join(json.dumps(r) for r in (
            {"reader": "ann", "task": "t1", "arm": "plain", "seconds": 10.0, "answer": "5173", "correct": True, "texts": "x"},
            {"reader": "ann", "task": "t2", "arm": "skinsuit", "seconds": 4.0, "answer": "48211", "correct": True, "texts": "x"},
            {"reader": "bob", "task": "t1", "arm": "skinsuit", "seconds": 6.0, "answer": "", "correct": False, "texts": "x"},
            {"reader": "bob", "task": "t2", "arm": "plain", "seconds": 8.0, "answer": "48211", "correct": True, "texts": "x"},
        )) + "\n")
        out = self.reading("report", str(self.session)).stdout
        self.assertIn("2 readers, 2 tasks, 4 answers", out)
        self.assertIn("plain       2 answers  median    9.0 s  correct 2/2 (100%)", out)
        self.assertIn("skinsuit    2 answers  median    5.0 s  correct 1/2 (50%)", out)
        self.assertNotIn("warning", out)


if __name__ == "__main__":
    unittest.main()
