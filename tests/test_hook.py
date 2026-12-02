import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
sys.path.insert(0, str(HOOK.parent))
import hook  # noqa: E402
from test_hosts import PARSER_DATA  # noqa: E402
HIT = "The class serves as a base for the parser, and the tests of the module use it for the checks."
DIGEST = (ROOT / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8")



def no_download(root):
    """A data folder whose fresh lock stands for a running install, so that no hook starts one."""
    parser = pathlib.Path(root) / "data" / "skinsuit" / "parser"
    parser.mkdir(parents=True)
    (parser / "lock").touch()
    return str(parser.parents[1])

class HookBase(unittest.TestCase):
    """A temporary state, config and data folder, and helpers that run the hook."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # A data folder of its own, so that a venv of the parser on this machine stays out of the run.
        self.env = {**os.environ, "XDG_STATE_HOME": self.tmp.name, "XDG_CONFIG_HOME": os.path.join(self.tmp.name, "config"),
                    "XDG_DATA_HOME": no_download(self.data_root())}
        self.state = pathlib.Path(self.tmp.name) / "skinsuit"

    def data_root(self):
        """A folder apart from the state, so that tests that list the state files do not see the data."""
        data = tempfile.TemporaryDirectory()
        self.addCleanup(data.cleanup)
        return data.name

    def hook(self, *args, payload=None):
        stdin = json.dumps(payload) if isinstance(payload, dict) else (payload or "")
        result = subprocess.run([sys.executable, str(HOOK), *args], input=stdin, capture_output=True, text=True, env=self.env, cwd=self.tmp.name)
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


class HookTest(HookBase):
    def test_hit_reaches_the_next_prompt_once(self):
        self.assertEqual(self.reply(HIT).stdout, "")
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
        self.reply(HIT)
        self.assertIsNone(self.prompt())
        self.assertIsNone(self.start())
        on = self.prompt(text="skinsuit")
        self.assertEqual(on["hookSpecificOutput"]["additionalContext"], DIGEST)
        self.reply(HIT)
        self.assertIn("copula-substitute", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_off_switch_clears_pending_hits(self):
        self.reply(HIT)
        self.prompt(text="normal mode")
        self.prompt(text="skinsuit")
        self.assertIsNone(self.prompt())

    def test_off_switch_needs_the_exact_phrase(self):
        self.prompt(text="stop skinsuit.")
        self.reply(HIT)
        self.assertIsNotNone(self.prompt())

    def test_french_reply_gets_french_families(self):
        self.reply("Il s'avère que le fichier de configuration est dans le dossier, et que la commande ne le lit pas.")
        context = self.prompt()["hookSpecificOutput"]["additionalContext"]
        self.assertIn("dramatic-reveal-fr", context)
        self.assertEqual(self.log()[-2]["lang"], "fr")

    def test_tell_in_indented_code_gets_no_reminder(self):
        self.reply("The command prints this line of the log, and the tests of the module read it:\n\n    The class serves as a base.\n")
        self.assertIsNone(self.prompt())
        self.assertEqual(self.log()[-2]["lang"], "en")

    def test_contrast_in_a_longer_reply(self):
        self.reply("I read the log of the run. It is not a bug, it is the expected order of the steps that the tool runs.")
        self.assertIn("negative-parallelism", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_clean_reply_gives_no_reminder(self):
        self.reply("The script reads the file and prints the result.")
        self.assertIsNone(self.prompt())

    def test_sessions_are_separate(self):
        self.reply(HIT, session="a")
        self.assertIsNone(self.prompt(session="b"))

    def test_bad_session_id_writes_nothing_outside(self):
        out = json.loads(self.reply(HIT, session="../x").stdout)
        self.assertIn("bad session id", out["systemMessage"])
        self.assertFalse((pathlib.Path(self.tmp.name) / "x.json").exists())
        written = sorted(str(p.relative_to(self.tmp.name)) for p in pathlib.Path(self.tmp.name).rglob("*") if p.is_file())
        self.assertEqual(written, ["skinsuit/claude/last-reply.payload", "skinsuit/hook.log"])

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
        self.reply(HIT)
        replay = self.hook("replay", "claude", "prompt", payload={"session_id": "s1"})
        self.assertIn('"hits": 1', replay.stderr)
        doctor = self.hook("doctor", "claude").stdout
        self.assertIn(f"state folder: {self.state}", doctor)
        self.assertIn("Stop: declared", doctor)
        self.assertIn("UserPromptSubmit: declared", doctor)
        self.assertIn('"event": "prompt"', doctor)

    def test_replay_reads_the_last_payload(self):
        self.reply(HIT)
        last = self.state / "claude" / "last-reply.payload"
        self.assertIn("serves as", last.read_text())
        self.assertEqual(last.stat().st_mode & 0o777, 0o600)
        replay = subprocess.run([sys.executable, str(HOOK), "replay", "claude", "reply"], stdin=last.open("rb"), capture_output=True, env=self.env, cwd=self.tmp.name)
        self.assertIn(b'"hits": 1', replay.stderr)

    def test_usage_error(self):
        result = subprocess.run([sys.executable, str(HOOK), "nohost", "reply"], capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 2)


class WiringTest(unittest.TestCase):
    def test_plugin_hooks_run_the_hook(self):
        hooks = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), ["SessionStart", "Stop", "UserPromptSubmit"])
        for event, arg in (("SessionStart", "session-start"), ("Stop", "reply"), ("UserPromptSubmit", "prompt")):
            command = hooks[event][0]["hooks"][0]["command"]
            self.assertTrue(command.startswith('"${CLAUDE_PLUGIN_ROOT}/executables/'))
            self.assertTrue(command.endswith(f'/skinsuit" hook claude {arg}'))



EN_STACK = ("The backup file path list of the project is long, and the tool reads it "
            "when it starts, so that the files are in the order that we want.")
FR = "Le fichier de la sauvegarde est dans le dossier du projet, et le script le lit quand il démarre, avec les autres."
RUNTIME_ID, MODEL_ID = "a1b2", "c3d4"
FOUND = {"noun-stack": ["file path list"], "dropped-that": [], "inanimate-subject": [], "long-gaps": []}


@unittest.skipIf(os.name == "nt", "the fake runtime is a shell script")
class ParserGateTest(HookBase):
    def ready(self, body="exit 0"):
        """Installed parser parts whose runtime is a shell script that runs body."""
        root = pathlib.Path(self.env["XDG_DATA_HOME"]) / "skinsuit" / "parser"
        runtime = root / "runtime" / RUNTIME_ID / "skinsuit-parser"
        runtime.parent.mkdir(parents=True, exist_ok=True)
        runtime.write_text(f"#!/bin/sh\n{body}\n")
        runtime.chmod(0o755)
        (root / "installed.json").write_text(json.dumps({"runtime": RUNTIME_ID, "model": MODEL_ID}))
        return runtime

    def results(self, suffix):
        return sorted((self.state / "claude" / "parser").glob(f"s1.*.{suffix}"))

    def put_result(self, found):
        (self.state / "claude" / "parser").mkdir(parents=True, exist_ok=True)
        (self.state / "claude" / "parser" / "s1.abc.found.json").write_text(json.dumps([found]))

    def test_english_reply_starts_a_parse(self):
        self.ready()
        self.reply(EN_STACK)
        self.assertTrue(self.log()[-1]["parse"])
        [reply] = self.results("reply")
        self.assertEqual(reply.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(reply.read_text(encoding="utf-8")), [EN_STACK])

    def test_no_parse_without_venv_french_short_or_families_off(self):
        self.reply(EN_STACK, session="missing")
        self.ready()
        self.reply(FR, session="fr")
        self.reply("OK.", session="short")
        config = pathlib.Path(self.env["XDG_CONFIG_HOME"]) / "skinsuit" / "config.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"families": {n: "off" for n in ("noun-stack", "dropped-that", "inanimate-subject", "long-gaps")}}))
        self.reply(EN_STACK, session="off")
        self.assertEqual(list((self.state / "claude").glob("**/*.reply")), [])
        self.assertFalse(any(e.get("parse") for e in self.log()))

    def test_a_reply_without_prose_starts_no_runtime(self):
        self.ready()
        path = self.state / "claude" / "s1.json"
        path.parent.mkdir(parents=True)
        self.assertFalse(hook.start_parse(path, "```\ncode\n```\n", (None, None)))
        self.assertEqual(self.results("reply"), [])

    def test_parser_only_hits_reach_the_next_prompt_once(self):
        self.put_result(FOUND)
        out = self.prompt()
        self.assertIn('noun-stack: "file path list" -> Break the stack', out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.results("found.json"), [])
        self.assertIsNone(self.prompt())

    def test_a_finding_list_is_cut_to_three_and_200_characters(self):
        self.put_result({**FOUND, "noun-stack": ["a b c", "d e f", "g h i", "j k l"], "long-gaps": ["x" * 300]})
        context = self.prompt()["hookSpecificOutput"]["additionalContext"]
        self.assertIn('noun-stack: "a b c; d e f; g h i" ->', context)
        self.assertIn(f'long-gaps: "{"x" * 200}" ->', context)

    def test_families_off_drop_parser_hits(self):
        config = pathlib.Path(self.env["XDG_CONFIG_HOME"]) / "skinsuit" / "config.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"families": {"noun-stack": "off"}}))
        self.put_result(FOUND)
        self.assertIsNone(self.prompt())

    def test_off_switch_deletes_parser_results(self):
        self.put_result(FOUND)
        self.prompt(text="stop skinsuit")
        self.assertEqual(self.results("found.json"), [])

    def test_old_parse_files_are_removed(self):
        folder = self.state / "claude" / "parser"
        folder.mkdir(parents=True)
        old = time.time() - 8 * 24 * 3600
        for name in ("x.abc.reply", "x.abc.found.json", "x.abc.parsed.tmp"):
            (folder / name).write_text("[]")
            os.utime(folder / name, (old, old))
        self.reply("OK.")
        self.assertEqual(sorted(p.name for p in folder.iterdir() if p.name.startswith("x.")), [])

    def test_unread_reply_marks_the_venv_broken(self):
        root = pathlib.Path(self.env["XDG_DATA_HOME"]) / "skinsuit" / "parser"
        (root / "ready").write_text("{}")
        folder = self.state / "claude" / "parser"
        folder.mkdir(parents=True)
        (folder / "s1.abc.reply").write_text("text")
        old = time.time() - hook.STALE - 60
        os.utime(folder / "s1.abc.reply", (old, old))
        self.prompt()
        self.assertFalse((root / "ready").exists())
        self.assertIn("did not start", json.loads((root / "failed").read_text())["error"])

    def test_failed_parse_start_keeps_the_regex_hits(self):
        self.ready().chmod(0o644)
        self.reply(HIT)
        self.assertIn("parse_error", self.log()[-1])
        self.assertIn("copula-substitute", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_doctor_prints_the_parser(self):
        self.assertIn("parser: installing in", self.hook("doctor", "claude").stdout)

    def test_parse_round_trip(self):
        if not PARSER_DATA:
            self.skipTest("needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
        self.env["XDG_DATA_HOME"] = PARSER_DATA
        self.reply(EN_STACK)
        deadline = time.time() + 120
        while not self.results("found.json") and time.time() < deadline:
            time.sleep(0.2)
        out = self.prompt()
        self.assertIn("noun-stack", out["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.prompt())


class ParserInstallTest(unittest.TestCase):
    """SessionStart starts the install of the parser. The hook runs in-process, with the start of the process replaced."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        names = {"XDG_STATE_HOME": "state", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
        env = mock.patch.dict(os.environ, {k: str(self.dir / v) for k, v in names.items()})
        env.start()
        self.addCleanup(env.stop)
        self.root = self.dir / "data" / "skinsuit" / "parser"
        spawn = mock.patch.object(hook.parser_env, "spawn")
        self.spawn = spawn.start()
        self.addCleanup(spawn.stop)

    def start(self):
        raw = json.dumps({"session_id": "s1", "source": "startup", "cwd": str(self.dir)}).encode()
        out, entry = hook.run("claude", "session-start", raw)
        self.assertNotIn("error", entry)
        return out.get("systemMessage")

    def failed(self, age, error="pip exited with 1"):
        self.root.mkdir(parents=True)
        data = {"time": time.time() - age, "error": error, "shown": False}
        (self.root / "failed").write_text(json.dumps(data))

    def test_missing_parser_starts_one_install(self):
        self.assertIn("installing its parser", self.start())
        self.assertEqual(self.spawn.call_args.args[0][-2:], ["install", "--reserved"])
        self.assertTrue((self.root / "lock").exists(), "the hook holds the lock for the install")
        self.assertIsNone(self.start())
        self.assertEqual(self.spawn.call_count, 1)

    def test_recent_failure_shows_once_without_an_install(self):
        self.failed(age=60)
        message = self.start()
        self.assertIn("pip exited with 1", message)
        self.assertIn("parser.log", message)
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_old_failure_installs_again_with_its_error(self):
        self.failed(age=hook.parser_env.RETRY + 60, error="boom")
        message = self.start()
        self.assertIn("installing its parser", message)
        self.assertIn("boom", message)
        self.spawn.assert_called_once()

    def test_no_install_with_the_parser_families_off(self):
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        off = {name: "off" for name in hook.parser_families.FAMILIES}
        (self.dir / "config" / "skinsuit" / "config.json").write_text(json.dumps({"families": off}))
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_no_install_when_ready(self):
        python = hook.parser_env.python()
        python.parent.mkdir(parents=True)
        python.touch()
        (self.root / "ready").write_text(json.dumps({"build": hook.parser_env.build_id()}))
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_failed_start_records_the_failure(self):
        self.spawn.side_effect = OSError("no such file")
        self.assertIn("did not start", self.start())
        self.assertEqual(hook.parser_env.status(), "failed")
        self.assertFalse((self.root / "lock").exists())

    def test_digest_survives_a_parser_error(self):
        raw = json.dumps({"session_id": "s1", "source": "startup", "cwd": str(self.dir)}).encode()
        with mock.patch.object(hook.parser_env, "due", side_effect=ValueError("boom")):
            out, entry = hook.run("claude", "session-start", raw)
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], DIGEST)
        self.assertIn("boom", out["systemMessage"])

if __name__ == "__main__":
    unittest.main()
