import contextlib
import hashlib
import io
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
import parser_families  # noqa: E402
from test_hosts import (ANTIGRAVITY_EDIT, ANTIGRAVITY_PRE, ANTIGRAVITY_START, ANTIGRAVITY_STOP, CLAUDE_CREATE,  # noqa: E402
                        CLAUDE_EDIT, CLAUDE_SUBAGENT, CODEX_ADD, CODEX_PROMPT, CODEX_START, CODEX_STOP, GEMINI_AFTER,
                        GEMINI_BEFORE, GEMINI_WRITE, PARSER_DATA, at, gemini_at)
HIT = "The class serves as a base for the parser, and the tests of the module use it for the checks."
DASH = "The class is a base for the parser — and the tests of the module use it for the checks."
DIGEST = (ROOT / "skills" / "skinsuit" / "digest.md").read_text(encoding="utf-8")



def no_download(root):
    """A data folder whose fresh lock stands for a running fetch, so that no hook starts one."""
    parser = pathlib.Path(root) / "data" / "skinsuit" / "parser"
    parser.mkdir(parents=True)
    (parser / "fetch.lock").touch()
    return str(parser.parents[1])

class HookBase(unittest.TestCase):
    """A temporary state, config and data folder, and helpers that run the hook."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        # A data folder of its own, so that the parser parts of this machine stay out of the run.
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

    def subagent(self, session="s1"):
        payload = {"session_id": session, "hook_event_name": "SubagentStart", "agent_id": "a1", "agent_type": "Explore"}
        out = self.hook("claude", "subagent-start", payload=payload).stdout
        return json.loads(out) if out else None

    def log(self):
        return [json.loads(l) for l in (self.state / "hook.log").read_text().splitlines()]


class HookTest(HookBase):
    def test_hit_reaches_the_next_prompt_once(self):
        self.assertEqual(self.reply(HIT).stdout, "")
        out = self.prompt()
        self.assertEqual(out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn('copula-substitute [en]: "serves as"', out["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.prompt())

    def test_session_start_prints_the_digest(self):
        out = self.start()["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SessionStart")
        self.assertEqual(out["additionalContext"], DIGEST)

    def test_a_subagent_gets_the_digest(self):
        out = self.subagent()["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "SubagentStart")
        self.assertEqual(out["additionalContext"], DIGEST)

    def test_off_switch(self):
        self.assertIsNone(self.prompt(text="Stop skinsuit\n"))
        self.reply(HIT)
        self.assertIsNone(self.prompt())
        self.assertIsNone(self.start())
        self.assertIsNone(self.subagent())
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
        self.assertIn("dramatic-reveal [fr]", context)
        self.assertEqual(self.log()[-2]["lang"], "fr")

    def test_tell_in_indented_code_gets_no_reminder(self):
        self.reply("The command prints this line of the log, and the tests of the module read it:\n\n    The class serves as a base.\n")
        self.assertIsNone(self.prompt())
        self.assertEqual(self.log()[-2]["lang"], "en")

    def test_contrast_in_a_longer_reply(self):
        self.reply("I read the log of the run. It is not a bug, it is the expected order of the steps that the tool runs.")
        self.assertIn("negative-parallelism", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_dash_with_no_language_gets_one_reminder(self):
        self.reply("Pushed \u2014 CI is green.")
        context = self.prompt()["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(context.count("em-dash"), 1)
        self.assertIsNone(self.log()[-2]["lang"])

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
        # A replay writes no log line, so the prompt line of doctor comes from a real prompt.
        self.prompt()
        doctor = self.hook("doctor", "claude").stdout
        self.assertIn(f"executable: {sys.executable}", doctor)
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


class FileCase(HookBase):
    """Helpers that write a file and run the edit hook of the Claude Code call that wrote it."""

    def settings(self, data):
        user = pathlib.Path(self.env["XDG_CONFIG_HOME"]) / "skinsuit" / "config.json"
        user.parent.mkdir(parents=True, exist_ok=True)
        user.write_text(json.dumps(data))
        return user

    def edit(self, payload, name="notes.md", session="s1", cwd=None):
        path = pathlib.Path(self.tmp.name) / name
        out = self.hook("claude", "edit", payload={**at(payload, path), "session_id": session, "cwd": cwd or self.tmp.name}).stdout
        return json.loads(out) if out else None

    def create(self, text, name="notes.md", session="s1", payload=CLAUDE_CREATE):
        """Write the file, then run the edit hook of the Write that created it."""
        (pathlib.Path(self.tmp.name) / name).write_text(text)
        return self.edit({**payload, "tool_input": {**payload["tool_input"], "content": text}}, name, session)

    def patch(self, text, added, name="notes.md"):
        """Write the file, then run the edit hook of an Edit that added the lines of added."""
        (pathlib.Path(self.tmp.name) / name).write_text(text)
        hunk = {"oldStart": 1, "oldLines": 1, "newStart": 1, "newLines": len(added), "lines": ["+" + line for line in added]}
        return self.edit({**CLAUDE_EDIT, "tool_response": {**CLAUDE_EDIT["tool_response"], "structuredPatch": [hunk]}}, name)

    def context(self, session="s1"):
        out = self.prompt(session)
        return out["hookSpecificOutput"]["additionalContext"] if out else None

    def journal(self, session="s1"):
        return self.state / "claude" / f"{session}.edits"


class FileGateTest(FileCase):
    """The edits of a turn, from the PostToolUse payloads of Claude Code, and the Stop that checks their lines.

    These tests set files to remind, so that the hits of the files go to the next prompt.
    """

    def setUp(self):
        super().setUp()
        self.settings({"files": "remind"})

    def test_an_added_line_reaches_the_next_prompt_once(self):
        self.create(f"# Notes\n\n{HIT}\n")
        self.reply("Done.")
        context = self.context()
        self.assertIn("skinsuit: the lines that your last turn added to files broke these rules:\n"
                      '  copula-substitute [en] -> Use is or has.\n    notes.md:3: "serves as"', context)
        self.assertNotIn("your last reply", context)
        self.assertIsNone(self.prompt())

    def test_a_reply_only_family_hits_the_reply_and_not_the_files(self):
        self.settings({"files": "remind", "families": {"em-dash": "reply-only"}})
        self.create(f"{DASH}\n")
        self.reply(DASH)
        context = self.context()
        self.assertIn("em-dash [en]: ", context)
        self.assertNotIn("notes.md", context)

    def test_a_line_from_before_the_turn_is_not_listed(self):
        added = "The tool serves as a guide for the parser, and the module reads it for the checks."
        self.patch(f"{HIT}\n\n{added}\n", [added])
        self.reply("Done.")
        context = self.context()
        self.assertIn('notes.md:3: "serves as"', context)
        self.assertNotIn("notes.md:1", context)

    def test_a_line_that_a_later_edit_removed_is_not_listed(self):
        self.create(f"{HIT}\n")
        self.patch("The class is a base for the parser.\n", ["The class is a base for the parser."])
        self.reply("Done.")
        self.assertIsNone(self.prompt())

    def test_a_file_outside_the_session_folder_or_not_markdown_records_nothing(self):
        (pathlib.Path(self.tmp.name) / "sub").mkdir()
        self.create(f"{HIT}\n", name="notes.txt")
        self.edit({**CLAUDE_CREATE, "tool_input": {**CLAUDE_CREATE["tool_input"], "content": HIT}}, cwd=os.path.join(self.tmp.name, "sub"))
        self.assertEqual([e["edits"] for e in self.log()], [0, 0])
        self.assertFalse(self.journal().exists())

    def test_an_off_session_records_no_edit(self):
        self.prompt(text="stop skinsuit")
        self.create(f"{HIT}\n")
        self.assertTrue(self.log()[-1]["off"])
        self.assertFalse(self.journal().exists())

    def test_the_off_and_on_phrases_drop_the_edits_of_a_turn_without_a_stop(self):
        self.create(f"{HIT}\n")
        self.prompt(text="stop skinsuit")
        self.prompt(text="skinsuit")
        self.reply("Done.")
        self.assertIsNone(self.prompt())

    def test_a_subagent_edit_is_left_out(self):
        self.create(f"{HIT}\n", payload=CLAUDE_SUBAGENT)
        self.assertTrue(self.log()[-1]["subagent"])
        self.assertFalse(self.journal().exists())

    def test_sessions_check_only_their_own_edits(self):
        self.create(f"{HIT}\n", session="s1")
        self.reply("Done.", session="s2")
        self.assertIsNone(self.prompt("s2"))
        self.reply("Done.", session="s1")
        self.assertIn('notes.md:1: "serves as"', self.context("s1"))

    def test_a_broken_journal_keeps_the_hits_of_the_reply(self):
        self.journal().mkdir(parents=True)
        (self.journal() / "bad.json").write_text("{")
        out = json.loads(self.reply(HIT).stdout)
        self.assertIn("the check of the edited files failed", out["systemMessage"])
        self.assertFalse((self.journal() / "bad.json").exists())
        self.assertIn('copula-substitute [en]: "serves as"', self.context())

    def test_file_hits_outlast_the_rewrite_after_a_block(self):
        self.settings({"gate": "block", "files": "remind"})
        self.create(f"{HIT}\n")
        block = json.loads(self.reply(HIT).stdout)
        self.assertEqual(block["decision"], "block")
        self.assertNotIn("notes.md", block["reason"])
        rewrite = self.hook("claude", "reply", payload={"session_id": "s1", "stop_hook_active": True, "last_assistant_message": "Done."})
        self.assertEqual(rewrite.stdout, "")
        self.assertIn('notes.md:1: "serves as"', self.context())

    def test_an_old_journal_is_removed(self):
        old, empty = self.state / "claude" / "old.edits", self.state / "claude" / "gone.edits"
        old.mkdir(parents=True)
        empty.mkdir()
        (old / "x.json").write_text("{}")
        week = time.time() - 8 * 24 * 3600
        for path in (old / "x.json", empty):
            os.utime(path, (week, week))
        self.prompt()
        self.assertFalse((old / "x.json").exists())
        self.assertFalse(empty.exists())

    def test_another_tool_gives_a_message(self):
        out = self.edit({**CLAUDE_CREATE, "tool_name": "Read"})
        self.assertIn("the edit hook of claude got the tool 'Read'", out["systemMessage"])


class FileQuestionTest(FileCase):
    """files at ask or fix: a hit in an added line blocks the Stop once, and the reason says what to do."""

    def setUp(self):
        super().setUp()
        self.user = self.settings({"files": "ask"})

    def block(self, text="Done.", **payload):
        out = self.hook("claude", "reply", payload={"session_id": "s1", "last_assistant_message": text, **payload}).stdout
        return json.loads(out) if out else None

    def test_ask_blocks_once_and_an_edit_during_the_rewrite_goes_to_the_prompt(self):
        self.create(f"# Notes\n\n{HIT}\n")
        out = self.block()
        self.assertEqual(out["decision"], "block")
        self.assertIn('  copula-substitute [en] -> Use is or has.\n    notes.md:3: "serves as"', out["reason"])
        self.assertIn("fix now, leave it, always fix, or never ask", out["reason"])
        self.assertIn("settings files fix", out["reason"])
        self.create(f"{HIT}\n", name="other.md")
        self.assertIsNone(self.block(stop_hook_active=True))
        context = self.context()
        self.assertIn('other.md:1: "serves as"', context)
        self.assertNotIn("notes.md", context)

    def test_the_command_in_the_reason_saves_the_answer(self):
        self.create(f"{HIT}\n")
        reason = self.block()["reason"]
        command = reason.split("For never ask, run `")[1].split("`")[0]
        result = subprocess.run(["bash", "-c", command], capture_output=True, text=True, env=self.env, cwd=self.tmp.name)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(self.user.read_text()), {"files": "remind"})

    def test_fix_asks_for_the_fix_without_the_question(self):
        self.settings({"files": "fix"})
        self.create(f"{HIT}\n")
        reason = self.block()["reason"]
        self.assertIn("Fix these lines in the files", reason)
        self.assertNotIn("always fix", reason)

    def test_ask_in_a_run_that_nobody_attends_asks_for_the_fix(self):
        self.env["CLAUDE_CODE_SESSION_ATTENDED"] = "0"
        self.create(f"{HIT}\n")
        reason = self.block()["reason"]
        self.assertIn("Fix these lines in the files", reason)
        self.assertNotIn("always fix", reason)

    def test_every_hit_of_a_file_is_listed(self):
        self.create(f"{HIT}\n\n{HIT}\n")
        reason = self.block()["reason"]
        self.assertIn('notes.md:1: "serves as"', reason)
        self.assertIn('notes.md:3: "serves as"', reason)

    def test_a_block_for_files_lists_the_hits_of_the_reply_as_advice(self):
        self.create(f"{HIT}\n")
        reason = self.block(HIT)["reason"]
        self.assertIn('Avoid them in your next reply:\n  copula-substitute [en]: "serves as"', reason)
        self.assertNotIn("Rewrite it", reason)
        self.assertIsNone(self.block("Done.", stop_hook_active=True))
        self.assertIsNone(self.prompt())

    def test_a_blocked_reply_and_the_files_share_one_reason(self):
        for mode, what in (("ask", "always fix"), ("fix", "Fix these lines")):
            with self.subTest(mode):
                self.settings({"gate": "block", "files": mode})
                self.prompt()
                self.create(f"{HIT}\n")
                reason = self.block(HIT)["reason"]
                self.assertIn("Rewrite it without them:\n  copula-substitute [en]", reason)
                self.assertIn('notes.md:1: "serves as"', reason)
                self.assertIn(what, reason)
                self.assertNotIn("Avoid them", reason)

    def test_a_stop_without_a_reply_still_blocks_for_the_files(self):
        for mode in ("ask", "fix"):
            with self.subTest(mode):
                self.settings({"files": mode})
                self.prompt()
                self.create(f"{HIT}\n")
                out = json.loads(self.hook("claude", "reply", payload={"session_id": "s1"}).stdout)
                self.assertEqual(out["decision"], "block")
                self.assertIn('notes.md:1: "serves as"', out["reason"])


EN_STACK = ("The backup file path list of the project is long, and the tool reads it "
            "when it starts, so that the files are in the order that we want.")
FR = "Le fichier de la sauvegarde est dans le dossier du projet, et le script le lit quand il démarre, avec les autres."
RUNTIME_ID, MODEL_ID = "a1b2", "c3d4"
FOUND = {"noun-stack": ["file path list"], "dropped-that": [], "inanimate-subject": [], "long-gaps": []}


@unittest.skipIf(os.name == "nt", "the fake runtime is a shell script")
class ParserGateTest(FileCase):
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

    def contents(self, suffix):
        return [json.loads(p.read_text(encoding="utf-8")) for p in self.results(suffix)]

    def put_result(self, *found, labels=None):
        """The findings of a finished job, with its labels; a job without labels comes from an older version."""
        folder = self.state / "claude" / "parser"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "s1.abc.found.json").write_text(json.dumps(found))
        if labels is not None:
            (folder / "s1.abc.at.json").write_text(json.dumps(labels))

    def test_english_reply_starts_a_parse(self):
        self.ready()
        self.reply(EN_STACK)
        self.assertTrue(self.log()[-1]["parse"])
        [reply] = self.results("reply")
        self.assertEqual(reply.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(reply.read_text(encoding="utf-8")), [EN_STACK])

    def test_a_block_for_files_still_parses_the_reply(self):
        self.ready()
        self.create(f"{HIT}\n")
        self.assertEqual(json.loads(self.reply(EN_STACK).stdout)["decision"], "block")
        self.assertEqual(self.contents("reply"), [[EN_STACK, HIT]])
        self.assertEqual(self.contents("at.json"), [[None, "notes.md"]])
        self.assertEqual(self.log()[-1]["parse"], 2)

    def test_an_edit_of_an_english_file_parses_only_its_added_lines(self):
        self.ready()
        self.patch(f"# Notes\n\n{HIT}\n{EN_STACK}\n", [EN_STACK])
        self.reply("OK.")
        self.assertEqual(self.contents("reply"), [[EN_STACK]])
        self.assertEqual(self.contents("at.json"), [["notes.md"]])

    def test_a_french_file_is_not_parsed(self):
        self.ready()
        self.create(f"{FR}\n")
        self.reply("OK.")
        self.assertEqual(self.results("reply"), [])

    def test_a_reply_only_parser_family_leaves_the_files_out(self):
        self.ready()
        self.settings({"files": "remind", "families": {
            "noun-stack": "reply-only", "dropped-that": "off", "inanimate-subject": "off", "long-gaps": "off"}})
        self.create(f"{EN_STACK}\n")
        self.reply(EN_STACK)
        self.assertEqual(self.contents("reply"), [[EN_STACK]])
        self.assertEqual(self.contents("at.json"), [[None]])

    def test_a_reply_with_the_top_score_in_english_starts_a_parse(self):
        self.ready()
        self.reply("An inline comment is a comment on the same line as a statement.")
        self.assertIsNone(self.log()[-1]["lang"])
        self.assertEqual(self.log()[-1]["top"], "en")
        self.assertTrue(self.log()[-1]["parse"])

    def test_a_russian_reply_starts_no_parse(self):
        self.ready()
        self.reply("Система читает файл и сохраняет результат, потому что это важно для всех пользователей.")
        self.assertEqual(self.log()[-1]["top"], "ru")
        self.assertFalse(self.log()[-1].get("parse"))

    def test_no_parse_without_parts_french_short_or_families_off(self):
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
        # The marker families read a table row, and the parser leaves it out.
        self.reply(f"| {EN_STACK} |\n")
        self.assertEqual(self.log()[-1]["top"], "en")
        self.assertNotIn("parse", self.log()[-1])
        self.assertEqual(self.results("reply"), [])

    def test_parser_only_hits_reach_the_next_prompt_once(self):
        self.put_result(FOUND)
        out = self.prompt()
        self.assertIn('noun-stack: "file path list" -> Break the stack', out["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.results("found.json"), [])
        self.assertIsNone(self.prompt())

    def test_a_file_hit_of_the_parser_lists_its_path(self):
        self.put_result(FOUND, FOUND, labels=[None, "notes.md"])
        context = self.prompt()["hookSpecificOutput"]["additionalContext"]
        self.assertIn('your last reply broke these rules. Fix them in this reply:\n  noun-stack: "file path list" -> Break', context)
        self.assertIn("the lines that your last turn added to files broke these rules:\n  noun-stack -> Break the stack", context)
        self.assertIn('\n    notes.md: "file path list"', context)
        self.assertEqual(self.results("at.json"), [])

    def test_a_reply_only_parser_family_drops_the_hits_of_files(self):
        self.settings({"families": {"noun-stack": "reply-only"}})
        self.put_result(FOUND, labels=["notes.md"])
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

    def test_unread_reply_is_deleted_and_counted(self):
        folder = self.state / "claude" / "parser"
        folder.mkdir(parents=True)
        for name, age in (("s1.abc.reply", hook.STALE + 60), ("s1.abc.at.json", hook.STALE + 60), ("s1.def.reply", 0)):
            (folder / name).write_text("text")
            os.utime(folder / name, (time.time() - age,) * 2)
        self.prompt()
        self.assertEqual([p.name for p in folder.glob("*.reply")], ["s1.def.reply"])
        self.assertEqual(list(folder.glob("*.at.json")), [])
        self.assertEqual(self.log()[-1]["stale"], 1)

    def test_failed_parse_start_keeps_the_regex_hits(self):
        self.ready().chmod(0o644)
        self.reply(HIT)
        self.assertIn("parse_error", self.log()[-1])
        self.assertIn("copula-substitute", self.prompt()["hookSpecificOutput"]["additionalContext"])

    def test_doctor_prints_the_parser(self):
        self.assertIn("parser: unreleased in", self.hook("doctor", "claude").stdout)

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

    def test_parse_round_trip_of_a_file(self):
        if not PARSER_DATA:
            self.skipTest("needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
        self.env["XDG_DATA_HOME"] = PARSER_DATA
        self.settings({"files": "remind"})
        self.create(f"# Notes\n\n{EN_STACK}\n")
        self.reply("OK.")
        deadline = time.time() + 120
        while not self.results("found.json") and time.time() < deadline:
            time.sleep(0.2)
        context = self.context()
        self.assertRegex(context, r'added to files broke these rules:\n(.*\n)*  noun-stack -> .*\n    notes\.md: "')


class ParserFetchTest(unittest.TestCase):
    """SessionStart starts the fetch of the parser. The hook runs in-process, with the start of the process replaced."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        names = {"XDG_STATE_HOME": "state", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
        env = mock.patch.dict(os.environ, {k: str(self.dir / v) for k, v in names.items()})
        env.start()
        self.addCleanup(env.stop)
        self.root = self.dir / "data" / "skinsuit" / "parser"
        release = self.dir / "parser.json"
        entry = {"id": "ab", "url": "file:///x", "sha256": "0"}
        release.write_text(json.dumps({"version": "1.2.0", "model": entry, "runtime": {hook.parser_parts.target(): entry}}))
        patch = mock.patch.object(hook.parser_parts, "RELEASE", release)
        patch.start()
        self.addCleanup(patch.stop)
        spawn = mock.patch.object(hook.parser_parts, "spawn")
        self.spawn = spawn.start()
        self.addCleanup(spawn.stop)

    def start(self):
        raw = json.dumps({"session_id": "s1", "source": "startup", "cwd": str(self.dir)}).encode()
        out, entry = hook.run("claude", "session-start", raw)
        self.assertNotIn("error", entry)
        return out.get("systemMessage")

    def failed(self, age, error="the download broke"):
        self.root.mkdir(parents=True)
        data = {"time": time.time() - age, "error": error, "shown": False, "ids": hook.parser_parts.wanted_ids()}
        (self.root / "fetch.failed").write_text(json.dumps(data))

    def test_missing_parser_starts_one_fetch(self):
        message = self.start()
        self.assertIn("downloading its parser", message)
        self.assertIn(str(self.root), message)
        self.assertIn("parser.log", message)
        self.assertEqual(self.spawn.call_args.args[0][-3:], ["parser", "fetch", "--reserved"])
        self.assertTrue((self.root / "fetch.lock").exists(), "the hook holds the lock for the fetch")
        self.assertIsNone(self.start())
        self.assertEqual(self.spawn.call_count, 1)

    def test_a_script_runs_isolated_and_a_frozen_executable_runs_itself(self):
        self.start()
        script = hook.root.SKILL / "scripts" / "skinsuit.py"
        self.assertEqual(self.spawn.call_args.args[0], [sys.executable, "-I", script, "parser", "fetch", "--reserved"])
        (self.root / "fetch.lock").unlink()
        with mock.patch.object(sys, "frozen", True, create=True):
            self.start()
        self.assertEqual(self.spawn.call_args.args[0], [sys.executable, "parser", "fetch", "--reserved"])

    def test_no_release_file_says_nothing_and_shows_no_failure(self):
        self.failed(age=60)
        with mock.patch.object(hook.parser_parts, "RELEASE", self.dir / "none.json"):
            self.assertIsNone(self.start())
        self.spawn.assert_not_called()
        self.assertFalse(json.loads((self.root / "fetch.failed").read_text())["shown"])

    def test_recent_failure_shows_once_without_a_fetch(self):
        self.failed(age=60)
        message = self.start()
        self.assertIn("the download broke", message)
        self.assertIn("parser.log", message)
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_old_failure_fetches_again_with_its_error(self):
        self.failed(age=hook.parser_parts.RETRY + 60, error="boom")
        message = self.start()
        self.assertIn("downloading its parser", message)
        self.assertIn("boom", message)
        self.spawn.assert_called_once()

    def test_no_fetch_with_the_parser_families_off(self):
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        off = {name: "off" for name in hook.parser_families.FAMILIES}
        (self.dir / "config" / "skinsuit" / "config.json").write_text(json.dumps({"families": off}))
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_no_fetch_when_ready(self):
        exe = hook.parser_parts.runtime_exe("ab")
        exe.parent.mkdir(parents=True)
        exe.touch()
        (self.root / "installed.json").write_text(json.dumps({"model": "ab", "runtime": "ab"}))
        self.assertIsNone(self.start())
        self.spawn.assert_not_called()

    def test_failed_start_records_the_failure(self):
        self.spawn.side_effect = OSError("no such file")
        self.assertIn("did not start", self.start())
        self.assertEqual(hook.parser_parts.status(), "failed")
        self.assertFalse((self.root / "fetch.lock").exists())

    def test_digest_survives_a_parser_error(self):
        raw = json.dumps({"session_id": "s1", "source": "startup", "cwd": str(self.dir)}).encode()
        with mock.patch.object(hook.parser_parts, "due", side_effect=ValueError("boom")):
            out, entry = hook.run("claude", "session-start", raw)
        self.assertEqual(out["hookSpecificOutput"]["additionalContext"], DIGEST)
        self.assertIn("boom", out["systemMessage"])

    def test_a_release_file_without_this_target_fails_once_and_is_due_after_a_day(self):
        release = json.loads(hook.parser_parts.RELEASE.read_text())
        release["runtime"] = {"Plan9-mips": release["runtime"][hook.parser_parts.target()]}
        hook.parser_parts.RELEASE.write_text(json.dumps(release))
        # The fetch runs in-process, where the hook would start a process.
        self.spawn.side_effect = lambda cmd, log: self.assertEqual(hook.parser_parts.fetch(reserved=True), 1)
        self.assertIn("downloading its parser", self.start())
        message = self.start()
        self.assertIn(hook.parser_parts.target(), message)
        self.assertIn("no parser runtime", message)
        self.assertIsNone(self.start(), "a failure shows once")
        self.assertEqual(self.spawn.call_count, 1)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            hook.doctor("claude")
        self.assertIn(f"parser: failed in {self.root}", out.getvalue())
        path = self.root / "fetch.failed"
        data = json.loads(path.read_text())
        path.write_text(json.dumps({**data, "time": time.time() - hook.parser_parts.RETRY - 60}))
        self.assertTrue(hook.parser_parts.due())

    def test_the_log_entry_has_the_status_when_a_message_shows(self):
        raw = json.dumps({"session_id": "s1", "source": "startup", "cwd": str(self.dir)}).encode()
        _, entry = hook.run("claude", "session-start", raw)
        self.assertEqual(entry["parser"], "installing")


PENDING = {"family": "copula-substitute [en]", "phrasing": "Use is or has.", "found": "serves as"}
WEEK_AGO = time.time() - 8 * 24 * 3600


class ReplayTest(unittest.TestCase):
    """A replay of each event of each host changes nothing under the state folder."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.state = self.root / "state" / "skinsuit"
        self.env = {"XDG_STATE_HOME": str(self.root / "state"), "XDG_CONFIG_HOME": str(self.root / "config"),
                    "XDG_DATA_HOME": str(self.root / "data")}
        (self.root / "notes.md").write_text(f"# Notes\n\n{HIT}\n", encoding="utf-8")
        self.transcript = self.root / "transcript.jsonl"
        self.transcript.write_text("\n".join(json.dumps(r) for r in [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT}]) + "\n", encoding="utf-8")

    def seed(self, host, session):
        """A state with pending hits, a journal, a finished parser result, a stale parser input and an old file."""
        folder = self.state / host
        (folder / "parser").mkdir(parents=True, exist_ok=True)
        (folder / f"{session}.json").write_text(json.dumps({"off": False, "pending": [PENDING], "blocked": None}))
        (folder / f"{session}.edits").mkdir(exist_ok=True)
        (folder / f"{session}.edits" / "e.json").write_text(
            json.dumps({"path": str(self.root / "notes.md"), "name": "notes.md", "added": [HIT]}))
        (folder / "parser" / f"{session}.abc.found.json").write_text(json.dumps([{f: [] for f in parser_families.PHRASING}]))
        (folder / "parser" / f"{session}.abc.at.json").write_text("[null]")
        for old in (folder / "parser" / f"{session}.old.reply", folder / "parser" / f"{session}.old.at.json",
                    folder / "gone.json"):
            old.write_text("[]")
            os.utime(old, (WEEK_AGO, WEEK_AGO))

    def snapshot(self):
        """A digest of the path, the type, the bytes and the modification time of everything under the state folder."""
        digest = hashlib.sha256()
        for path in sorted([self.state, *self.state.rglob("*")]):
            stat = path.stat()
            digest.update(f"{path.relative_to(self.state)}|{path.is_dir()}|{stat.st_mtime_ns}|".encode())
            digest.update(b"" if path.is_dir() else path.read_bytes())
        return digest.hexdigest()

    def replay(self, host, event, payload):
        with mock.patch.dict(os.environ, self.env), mock.patch.object(hook, "start_parse") as parse, \
                mock.patch.object(hook, "parser_note") as note, mock.patch.object(hook.parser_parts, "spawn") as spawn:
            before = self.snapshot()
            out, entry = hook.run(host, event, json.dumps(payload).encode(), replay=True)
            self.assertEqual(self.snapshot(), before, (host, event, entry))
        self.assertNotIn("error", entry, (host, event))
        for called in (parse, note, spawn):
            called.assert_not_called()
        return out, entry

    def test_a_replay_of_each_event_of_each_host_changes_nothing(self):
        cwd = {"cwd": str(self.root)}
        stop = {**ANTIGRAVITY_STOP, **cwd, "transcriptPath": str(self.transcript)}
        pre = {**ANTIGRAVITY_PRE, **cwd}
        cases = [
            ("claude", "a1", "session-start", {"session_id": "a1", "source": "startup", **cwd}, None),
            ("claude", "a1", "subagent-start", {"session_id": "a1", "agent_id": "x1", **cwd}, None),
            ("claude", "a1", "edit", {**at(CLAUDE_CREATE, self.root / "notes.md"), **cwd}, "edits"),
            ("claude", "a1", "reply", {"session_id": "a1", "last_assistant_message": HIT, **cwd}, "hits"),
            ("claude", "a1", "prompt", {"session_id": "a1", "prompt": "next", **cwd}, "hits"),
            ("claude", "a1", "prompt", {"session_id": "a1", "prompt": "stop skinsuit", **cwd}, "off"),
            ("codex", "c1", "session-start", {**CODEX_START, **cwd}, None),
            ("codex", "c1", "subagent-start", {"session_id": "c1", "agent_id": "x1", **cwd}, None),
            ("codex", "c1", "edit", {**CODEX_ADD, **cwd}, "edits"),
            ("codex", "c1", "reply", {**CODEX_STOP, **cwd}, "hits"),
            ("codex", "c1", "prompt", {**CODEX_PROMPT, **cwd}, "hits"),
            ("gemini", "g1", "edit", {**gemini_at(GEMINI_WRITE, self.root / "notes.md"), **cwd}, "edits"),
            ("gemini", "g1", "reply", {**GEMINI_AFTER, **cwd}, "hits"),
            ("gemini", "g1", "prompt", {**GEMINI_BEFORE, **cwd}, "hits"),
            ("antigravity", "ag1", "session-start", {**ANTIGRAVITY_START, **cwd}, None),
            ("antigravity", "ag1", "edit", {**ANTIGRAVITY_EDIT, **cwd}, "edits"),
            ("antigravity", "ag1", "reply", stop, "hits"),
            ("antigravity", "ag1", "reply", {**stop, "terminationReason": "USER_CANCELED"}, "termination"),
            ("antigravity", "ag1", "prompt", pre, "hits"),
            ("antigravity", "ag1", "prompt", {**pre, "lastUserInput": "stop skinsuit"}, "off"),
        ]
        for host, session, event, payload, key in cases:
            with self.subTest(host=host, event=event, key=key):
                self.seed(host, session)
                out, entry = self.replay(host, event, payload)
                if key:
                    self.assertIn(key, entry)
                else:
                    self.assertTrue(out)

    def test_a_replay_of_a_retry_shows_the_block_again(self):
        (self.root / "config" / "skinsuit").mkdir(parents=True)
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"gate": "block"}')
        stop = {**ANTIGRAVITY_STOP, "cwd": str(self.root), "transcriptPath": str(self.transcript)}
        claude = {"session_id": "a1", "last_assistant_message": HIT, "cwd": str(self.root)}
        for host, payload, retry, decision in (("claude", claude, {"stop_hook_active": True}, "block"),
                                               ("antigravity", stop, {"continuationActive": True}, "continue")):
            with self.subTest(host=host), mock.patch.dict(os.environ, self.env):
                live, _ = hook.run(host, "reply", json.dumps(payload).encode())
                self.assertEqual(live["decision"], decision)
            with self.subTest(host=host, replay=True):
                out, entry = self.replay(host, "reply", {**payload, **retry})
                self.assertEqual(out["decision"], decision)
                self.assertEqual(entry["block"], 1)
                # The entry has the record as the host module read it, before the replay cleared the again flag.
                self.assertTrue(entry["record"]["again"])

    def test_a_replay_prints_the_record_without_the_reply(self):
        payload = {"session_id": "a1", "last_assistant_message": HIT, "cwd": str(self.root)}
        result = subprocess.run([sys.executable, str(HOOK), "replay", "claude", "reply"], input=json.dumps(payload),
                                capture_output=True, text=True, env={**os.environ, **self.env})
        printed = json.loads(result.stderr)
        self.assertEqual(printed["record"]["session"], "a1")
        self.assertNotIn("reply", printed["record"])
        self.assertNotIn(HIT, result.stderr)
        self.assertFalse(self.state.exists())


if __name__ == "__main__":
    unittest.main()
