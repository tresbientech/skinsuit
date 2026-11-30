import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
DIGEST = (ROOT / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8")


class HookTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.env = {**os.environ, "XDG_STATE_HOME": self.tmp.name}
        self.state = pathlib.Path(self.tmp.name) / "skinsuit"

    def hook(self, *args, payload=None):
        stdin = json.dumps(payload) if isinstance(payload, dict) else (payload or "")
        result = subprocess.run([sys.executable, str(HOOK), *args], input=stdin, capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def reply(self, text, session="s1"):
        return self.hook("claude", "reply", payload={"session_id": session, "last_assistant_message": text})

    def prompt(self, session="s1", text="next"):
        out = self.hook("claude", "prompt", payload={"session_id": session, "prompt": text}).stdout
        return json.loads(out) if out else None

    def start(self, session="s1"):
        out = self.hook("claude", "session-start", payload={"session_id": session, "source": "startup"}).stdout
        return json.loads(out) if out else None

    def log(self):
        return [json.loads(l) for l in (self.state / "hook.log").read_text().splitlines()]

    def test_hit_reaches_the_next_prompt_once(self):
        self.assertEqual(self.reply("The class serves as a base.").stdout, "")
        out = self.prompt()
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn('copula-substitute: "serves as"', out["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.prompt())

    def test_session_start_prints_the_digest(self):
        out = self.start()["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertEqual(out["additionalContext"], DIGEST)

    def test_off_switch(self):
        self.assertIsNone(self.prompt(text="Stop skinsuit\n"))
        self.reply("The class serves as a base.")
        self.assertIsNone(self.prompt())
        self.assertIsNone(self.start())
        on = self.prompt(text="skinsuit")
        self.assertEqual(on["hookSpecificOutput"]["additionalContext"], DIGEST)
        self.reply("The class serves as a base.")
        self.assertIn("copula-substitute", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_off_switch_clears_pending_hits(self):
        self.reply("The class serves as a base.")
        self.prompt(text="normal mode")
        self.prompt(text="skinsuit")
        self.assertIsNone(self.prompt())

    def test_off_switch_needs_the_exact_phrase(self):
        self.prompt(text="stop skinsuit.")
        self.reply("The class serves as a base.")
        self.assertIsNotNone(self.prompt())

    def test_clean_reply_gives_no_reminder(self):
        self.reply("The script reads the file and prints the result.")
        self.assertIsNone(self.prompt())

    def test_sessions_are_separate(self):
        self.reply("The class serves as a base.", session="a")
        self.assertIsNone(self.prompt(session="b"))

    def test_bad_session_id_writes_nothing_outside(self):
        out = json.loads(self.reply("The class serves as a base.", session="../x").stdout)
        self.assertIn("bad session id", out["systemMessage"])
        self.assertFalse((pathlib.Path(self.tmp.name) / "x.json").exists())
        self.assertEqual(sorted(p.name for p in (self.state).iterdir()), ["hook.log"])

    def test_missing_reply_field_is_logged(self):
        result = self.hook("claude", "reply", payload={"session_id": "s1", "other": 1})
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.log()[-1]["keys"], ["other", "session_id"])
        self.assertEqual(self.log()[-1]["reply"], "missing")

    def test_corrupt_state_gives_a_message(self):
        (self.state / "claude").mkdir(parents=True)
        (self.state / "claude" / "s1.json").write_text("{not json")
        out = self.prompt()
        self.assertIn("corrupt state file", out["systemMessage"])

    def test_old_state_is_removed(self):
        (self.state / "claude").mkdir(parents=True)
        old = self.state / "claude" / "old.json"
        old.write_text('{"off": false, "pending": []}')
        week = time.time() - 8 * 24 * 3600
        os.utime(old, (week, week))
        self.prompt()
        self.assertFalse(old.exists())

    def test_doctor_and_replay(self):
        self.reply("The class serves as a base.")
        replay = self.hook("replay", "claude", "prompt", payload={"session_id": "s1"})
        self.assertIn('"hits": 1', replay.stderr)
        doctor = self.hook("doctor", "claude").stdout
        self.assertIn(f"state folder: {self.state}", doctor)
        self.assertIn("Stop: declared", doctor)
        self.assertIn("UserPromptSubmit: declared", doctor)
        self.assertIn('"event": "prompt"', doctor)

    def test_usage_error(self):
        result = subprocess.run([sys.executable, str(HOOK), "nohost", "reply"], capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 2)


class WiringTest(unittest.TestCase):
    def test_plugin_hooks_run_the_hook(self):
        hooks = json.loads((ROOT / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), ["SessionStart", "Stop", "UserPromptSubmit"])
        for event, arg in (("SessionStart", "session-start"), ("Stop", "reply"), ("UserPromptSubmit", "prompt")):
            command = hooks[event][0]["hooks"][0]["command"]
            self.assertIn(f"skills/skinsuit/scripts/hook.py\" claude {arg}", command)


if __name__ == "__main__":
    unittest.main()
