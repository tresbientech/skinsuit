"""Unit tests for Antigravity wire-protocol helpers and hook integration."""

import contextlib
import io
import json
import os
import pathlib
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "skinsuit" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import antigravity  # noqa: E402
import edits  # noqa: E402
import hook  # noqa: E402


class AntigravityHelpersTest(unittest.TestCase):
    def test_session_id_reads_conversation_id(self):
        self.assertEqual(antigravity.session_id({"conversationId": "conv-123"}), "conv-123")
        self.assertIsNone(antigravity.session_id({"session_id": "ignored"}))

    def test_workspace_cwd_prefers_cwd_then_workspace_paths_then_none(self):
        self.assertEqual(antigravity.workspace_cwd({"cwd": "/proj", "workspacePaths": ["/other"]}), "/proj")
        self.assertEqual(antigravity.workspace_cwd({"workspacePaths": ["/proj", "/other"]}), "/proj")
        self.assertIsNone(antigravity.workspace_cwd({"workspacePaths": []}))
        self.assertIsNone(antigravity.workspace_cwd({}))

    def test_write_for_all_events(self):
        self.assertEqual(antigravity.write("session-start", None), {})
        self.assertEqual(antigravity.write("prompt", {"context": None, "note": None}), {})
        self.assertEqual(
            antigravity.write("session-start", {"context": "Digest", "note": "Downloading"}),
            {
                "injectSteps": [
                    {"systemMessage": {"systemMessage": "Digest"}},
                    {"systemMessage": {"systemMessage": "", "metadata": {"user_markdown": "Downloading"}}},
                ]
            },
        )
        self.assertEqual(
            antigravity.write("prompt", {"note": "error note"}),
            {"injectSteps": [{"systemMessage": {"systemMessage": "", "metadata": {"user_markdown": "error note"}}}]},
        )
        self.assertEqual(antigravity.write("reply", {"block": "Rewrite it.", "note": None}),
                         {"decision": "continue", "reason": "Rewrite it."})
        self.assertEqual(antigravity.write("reply", {"block": None, "note": "hidden error"}), {})
        self.assertEqual(antigravity.write("reply", None), {})
        self.assertEqual(antigravity.write("edit", {"note": "hidden error"}), {})
        self.assertEqual(antigravity.write("edit", None), {})

    def test_declared_reads_flat_and_grouped_handlers(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "hooks.json"
            path.write_text(json.dumps({"skinsuit": {
                "SessionStart": [{"type": "command", "command": "cmd-start"}],
                "PostToolUse": [{"matcher": "write_file|edit_file", "hooks": [{"command": "cmd-edit"}]}],
            }}), encoding="utf-8")
            self.assertEqual(antigravity.declared(path), {"SessionStart": ["cmd-start"], "PostToolUse": ["cmd-edit"]})

    def test_declared_raises_on_a_wrong_shape(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "hooks.json"
            for data in ({"other": {}}, {"skinsuit": {"Stop": [{"type": "command"}]}}):
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(KeyError):
                    antigravity.declared(path)

    def test_declared_raises_on_invalid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "hooks.json"
            path.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(ValueError):
                antigravity.declared(path)

    def test_command_line_uses_powershell_on_windows_and_shlex_on_unix(self):
        with mock.patch.object(hook, "cli", return_value=["C:\\a folder\\skinsuit.exe"]), mock.patch.object(hook.os, "name", "nt"):
            line = hook.command_line("antigravity", "settings", "files", "fix")
            self.assertTrue(line.startswith("& 'C:\\a folder\\skinsuit.exe' "))
            self.assertIn("'settings' 'files' 'fix'", line)
        with mock.patch.object(hook, "cli", return_value=["/a folder/skinsuit"]), mock.patch.object(hook.os, "name", "posix"):
            line = hook.command_line("antigravity", "settings", "files", "fix")
            self.assertEqual(line, "'/a folder/skinsuit' settings files fix")


class AntigravityDoctorAndParserTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        names = {"XDG_STATE_HOME": "state", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
        env = mock.patch.dict(os.environ, {k: str(self.dir / v) for k, v in names.items()})
        env.start()
        self.addCleanup(env.stop)

    def test_session_start_emits_parser_notice_as_user_markdown(self):
        release = self.dir / "parser.json"
        entry = {"id": "ab", "url": "file:///x", "sha256": "0"}
        release.write_text(
            json.dumps({"version": "1.2.0", "model": entry, "runtime": {hook.parser_parts.target(): entry}}),
            encoding="utf-8",
        )
        with mock.patch.object(hook.parser_parts, "RELEASE", release), mock.patch.object(hook.parser_parts, "spawn") as spawn:
            raw = json.dumps({"conversationId": "c1", "cwd": str(self.dir)}).encode("utf-8")
            out, log_entry = hook.run("antigravity", "session-start", raw)
        self.assertNotIn("error", log_entry)
        self.assertEqual(spawn.call_count, 1)
        steps = out["injectSteps"]
        self.assertEqual(len(steps), 2)
        self.assertIn("# skinsuit", steps[0]["systemMessage"]["systemMessage"])
        self.assertEqual(steps[1]["systemMessage"]["systemMessage"], "")
        self.assertIn("downloading its parser", steps[1]["systemMessage"]["metadata"]["user_markdown"])

    def test_doctor_reports_a_wiring_file_without_hooks(self):
        wiring = self.dir / "plugin.json"
        wiring.write_text('{"name": "skinsuit"}', encoding="utf-8")
        buf = io.StringIO()
        with mock.patch.object(hook.claude, "WIRING", wiring), contextlib.redirect_stdout(buf):
            hook.doctor("claude")
        self.assertIn("has no key 'hooks'", buf.getvalue())
        self.assertIn("Stop: MISSING", buf.getvalue())

    def test_doctor_reports_malformed_json(self):
        bad = self.dir / "hooks.json"
        bad.write_text("{bad json", encoding="utf-8")
        buf = io.StringIO()
        with mock.patch.object(antigravity, "WIRING", bad), contextlib.redirect_stdout(buf):
            hook.doctor("antigravity")
        text = buf.getvalue()
        self.assertIn("is not plain JSON", text)
        for event in antigravity.EVENTS.values():
            self.assertIn(f"{event}: MISSING", text)


class AntigravityTranscriptAndFastPathTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        names = {"XDG_STATE_HOME": "state", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
        env = mock.patch.dict(os.environ, {k: str(self.dir / v) for k, v in names.items()})
        env.start()
        self.addCleanup(env.stop)

    def write_jsonl(self, name, records, trailing_raw=b""):
        path = self.dir / name
        raw = b"\r\n".join(json.dumps(r, ensure_ascii=False).encode("utf-8") for r in records) + trailing_raw
        path.write_bytes(raw)
        return path

    def test_reverse_jsonl_handles_multibyte_chunks_crlf_and_corrupt_tail(self):
        records = [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "café — première"},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "réponse naïve 🚀"},
            {"step_index": 2, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "dernière ligne"},
        ]
        path = self.write_jsonl("transcript.jsonl", records, trailing_raw=b"\r\n{corrupt tail")
        for size in (7, 13, 29, 64, 1024):
            got = list(antigravity._iter_reverse_jsonl(path, chunk_size=size))
            self.assertEqual([r["step_index"] for r in got], [2, 1, 0], size)
            self.assertEqual(got[1]["content"], "réponse naïve 🚀", size)

    def test_reverse_jsonl_skips_a_broken_first_line(self):
        path = self.dir / "transcript.jsonl"
        reply = {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "The reply."}
        path.write_bytes(b"{broken first line\n" + json.dumps(reply).encode("utf-8") + b"\n")
        for size in (5, 64):
            self.assertEqual(list(antigravity._iter_reverse_jsonl(path, chunk_size=size)), [reply], size)
        self.assertEqual(antigravity.read_reply(str(path), {}), ("The reply.", 1))

    def test_read_reply_stops_at_user_input_and_latest_planner_response(self):
        # Turn 1 had a reply; turn 2 has only USER_INPUT -> must return None.
        t1 = self.write_jsonl(
            "t1.jsonl",
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Old reply."},
                {"step_index": 2, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t1"},
            ],
        )
        self.assertEqual(antigravity.read_reply(str(t1), {}), (None, None))

        # Latest PLANNER_RESPONSE lacks content -> must NOT fall through to earlier tool-call prose.
        t2 = self.write_jsonl(
            "t2.jsonl",
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Thinking prose."},
                {"step_index": 2, "source": "MODEL", "type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file"}]},
            ],
        )
        self.assertEqual(antigravity.read_reply(str(t2), {}), (None, 2))

    def test_read_reply_resolves_truncated_content_from_full_transcript(self):
        compact = self.write_jsonl(
            "transcript.jsonl",
            [
                {"step_index": 0, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "short...", "truncated_fields": ["content"]},
            ],
        )
        self.write_jsonl(
            "transcript_full.jsonl",
            [
                {"step_index": 0, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Full untruncated text."},
            ],
        )
        entry = {}
        self.assertEqual(antigravity.read_reply(str(compact), entry), ("Full untruncated text.", 0))
        self.assertNotIn("transcript_truncated", entry)

        (self.dir / "transcript_full.jsonl").unlink()
        entry = {}
        self.assertEqual(antigravity.read_reply(str(compact), entry), ("short...", 0))
        self.assertTrue(entry.get("transcript_truncated"))

    def test_read_of_a_stop(self):
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
            {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Done."},
        ])
        stop = {"conversationId": "c1", "cwd": "/proj", "transcriptPath": str(t), "lastUserInput": "fix it"}
        for extra in ({}, {"terminationReason": "NO_TOOL_CALL"}, {"terminationReason": ""}):
            record = antigravity.read("reply", {**stop, **extra}, {})
            self.assertEqual(record, {"session": "c1", "cwd": "/proj", "prompt": "fix it", "reply": "Done.", "step": 1,
                                      "again": False, "turn_ends": True}, extra)
        self.assertTrue(antigravity.read("reply", {**stop, "continuationActive": True}, {})["again"])
        # A Stop that the user or an error ended reads no transcript.
        entry = {}
        record = antigravity.read("reply", {**stop, "transcriptPath": 5, "terminationReason": "USER_CANCELED"}, entry)
        self.assertEqual(record, {"session": "c1", "cwd": "/proj", "prompt": "fix it", "aborted": True})
        self.assertEqual(entry, {"termination": "USER_CANCELED"})
        # Antigravity can leave out lastUserInput, and both events then read it as "".
        for event in ("reply", "prompt"):
            self.assertEqual(antigravity.read(event, {"conversationId": "c1", "lastUserInput": None}, {})["prompt"], "")

    def test_read_of_a_prompt_takes_the_turn_from_the_transcript_or_guesses_it(self):
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 4, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t4"}])
        pre = {"conversationId": "c1", "cwd": "/proj", "lastUserInput": "hi", "initialNumSteps": 7}
        self.assertEqual(antigravity.read("prompt", {**pre, "transcriptPath": str(t)}, {}),
                         {"session": "c1", "cwd": "/proj", "prompt": "hi", "turn": [4, "t4"], "turn_guessed": False})
        self.assertEqual(antigravity.read("prompt", pre, {}),
                         {"session": "c1", "cwd": "/proj", "prompt": "hi", "turn": 7, "turn_guessed": True})

    def test_a_prompt_in_the_same_turn_is_skipped_without_a_trace(self):
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"}])
        p = {"conversationId": "c1", "cwd": str(self.dir), "transcriptPath": str(t), "lastUserInput": "fix it"}
        out, entry = hook.run("antigravity", "prompt", json.dumps(p).encode("utf-8"))
        self.assertEqual(out, {})
        self.assertNotIn("skipped", entry)
        log = self.dir / "state" / "skinsuit" / "hook.log"
        last = self.dir / "state" / "skinsuit" / "antigravity" / "last-prompt.payload"
        before = (log.read_bytes(), last.read_bytes())
        # A later call of the same turn, with a payload that differs, leaves the log and the last payload as they were.
        mid = json.dumps({**p, "invocationNum": 2}).encode("utf-8")
        with mock.patch.object(hook.config, "load", side_effect=AssertionError("a skip loads no settings")):
            out, entry = hook.run("antigravity", "prompt", mid)
            self.assertEqual(out, {})
            self.assertTrue(entry["skipped"])
            self.assertEqual((log.read_bytes(), last.read_bytes()), before)
            out, entry = hook.run("antigravity", "prompt", mid, replay=True)
        self.assertTrue(entry["skipped"])
        self.assertEqual(entry["record"]["turn"], [0, "t0"])

    def test_the_continuation_after_a_block_is_skipped_when_the_turn_is_a_guess(self):
        state_path = self.dir / "state" / "skinsuit" / "antigravity" / "c3.json"
        state_path.parent.mkdir(parents=True)
        state = {"off": False, "pending": [], "blocked": "rewrite", "blocked_input": "fix it", "turn": 1}
        state_path.write_text(json.dumps(state), encoding="utf-8")
        p = {"conversationId": "c3", "cwd": str(self.dir), "initialNumSteps": 3, "lastUserInput": "fix it"}
        out, entry = hook.run("antigravity", "prompt", json.dumps(p).encode("utf-8"))
        self.assertEqual(out, {})
        self.assertTrue(entry["skipped"])
        self.assertEqual(json.loads(state_path.read_text(encoding="utf-8")), state)
        # Another prompt is a new turn, and it clears the block.
        out, entry = hook.run("antigravity", "prompt", json.dumps({**p, "lastUserInput": "next"}).encode("utf-8"))
        self.assertNotIn("skipped", entry)
        live = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual((live["blocked"], live["turn"]), (None, 3))
        self.assertNotIn("blocked_input", live)

    def test_a_stop_without_a_block_ends_the_block_of_the_turn(self):
        # The transcript has no user record, and the operator sends the same prompt again.
        state_path = self.dir / "state" / "skinsuit" / "antigravity" / "c4.json"
        state_path.parent.mkdir(parents=True)
        state_path.write_text(json.dumps({"off": False, "pending": [], "blocked": "rewrite", "blocked_step": 2,
                                          "blocked_input": "fix it", "turn": 1}), encoding="utf-8")
        stop = {"conversationId": "c4", "cwd": str(self.dir), "lastUserInput": "fix it", "continuationActive": True}
        out, entry = hook.run("antigravity", "reply", json.dumps(stop).encode("utf-8"))
        self.assertEqual((out, entry["reply"]), ({}, "missing"))
        live = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertIsNone(live["blocked"])
        p = {"conversationId": "c4", "cwd": str(self.dir), "initialNumSteps": 5, "lastUserInput": "fix it"}
        out, entry = hook.run("antigravity", "prompt", json.dumps(p).encode("utf-8"))
        self.assertNotIn("skipped", entry)

    def test_the_retry_of_a_block_reads_the_same_step_as_missing(self):
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        (self.dir / "config" / "skinsuit" / "config.json").write_text('{"gate": "block"}', encoding="utf-8")
        hit_text = "The class serves as a base for the parser, and the tests of the module use it for the checks."
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 0, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": hit_text}])
        stop = {"conversationId": "c5", "cwd": str(self.dir), "transcriptPath": str(t), "lastUserInput": "write"}
        out, entry = hook.run("antigravity", "reply", json.dumps(stop).encode("utf-8"))
        self.assertEqual(out["decision"], "continue")
        state_path = self.dir / "state" / "skinsuit" / "antigravity" / "c5.json"
        self.assertEqual(json.loads(state_path.read_text(encoding="utf-8"))["blocked_step"], 0)
        # The continuation has the prompt of the block, and its transcript has no user record.
        pre = {"conversationId": "c5", "cwd": str(self.dir), "initialNumSteps": 9, "lastUserInput": "write"}
        out, entry = hook.run("antigravity", "prompt", json.dumps(pre).encode("utf-8"))
        self.assertTrue(entry["skipped"])
        # The step 0 is falsy, and it still marks the reply as the one of the block.
        out, entry = hook.run("antigravity", "reply", json.dumps(stop).encode("utf-8"))
        self.assertEqual((out, entry["reply"]), ({}, "missing"))

    def test_the_off_command_and_a_cancelled_stop_delete_their_files(self):
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 5, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "2026-12-07T00:02:00Z"}])
        p = {"conversationId": "c1", "cwd": str(self.dir), "transcriptPath": str(t), "lastUserInput": "stop skinsuit"}
        state_path = self.dir / "state" / "skinsuit" / "antigravity" / "c1.json"
        parser_dir = state_path.parent / "parser"
        parser_dir.mkdir(parents=True)
        state_path.write_text(json.dumps({"off": False, "blocked": None, "blocked_input": "x", "turn": [0, "t0"],
                                          "pending": [{"family": "em-dash [en]", "found": "—", "phrasing": "Drop it."}]}),
                              encoding="utf-8")
        hook.private(parser_dir / "c1.done.found.json", [{f: [] for f in hook.parser_families.PHRASING}])
        (parser_dir / "c1.done.at.json").write_text("[null]", encoding="utf-8")
        (parser_dir / "c1.old.reply").write_text("[]", encoding="utf-8")
        (parser_dir / "c1.old.at.json").write_text("[null]", encoding="utf-8")
        old_t = time.time() - hook.STALE - 60
        os.utime(parser_dir / "c1.old.reply", (old_t, old_t))
        # An active job whose .reply the runtime has taken, and whose .at.json waits for its .found.json.
        (parser_dir / "c1.inflight.at.json").write_text("[null]", encoding="utf-8")
        off_out, off_entry = hook.run("antigravity", "prompt", json.dumps(p).encode("utf-8"))
        self.assertEqual(off_out, {})
        self.assertNotIn("error", off_entry)
        self.assertTrue(off_entry.get("off"))
        self.assertEqual(off_entry.get("stale"), 1)
        self.assertEqual(sorted(f.name for f in parser_dir.iterdir()), ["c1.inflight.at.json"])
        self.assertEqual(json.loads(state_path.read_text(encoding="utf-8"))["pending"], [])

        journal = state_path.with_suffix(".edits")
        journal.mkdir(parents=True, exist_ok=True)
        (journal / "corrupt.json").write_text("{broken", encoding="utf-8")
        state = json.loads(state_path.read_text(encoding="utf-8"))
        state_path.write_text(json.dumps({**state, "blocked": "rewrite", "blocked_step": 1, "blocked_input": "x"}),
                              encoding="utf-8")
        with mock.patch.object(hook.config, "load", side_effect=AssertionError("a cancelled Stop loads no settings")):
            stop_out, stop_entry = hook.run(
                "antigravity",
                "reply",
                json.dumps({"conversationId": "c1", "terminationReason": "USER_CANCELED"}).encode("utf-8"),
            )
        self.assertEqual(stop_out, {})
        self.assertEqual(stop_entry.get("termination"), "USER_CANCELED")
        self.assertEqual(list(journal.glob("*.json")), [])
        live = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertIsNone(live["blocked"])
        self.assertNotIn("blocked_input", live)

    def test_a_broken_settings_file_still_lets_the_calls_of_a_turn_skip(self):
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        (self.dir / "config" / "skinsuit" / "config.json").write_text("{broken", encoding="utf-8")
        t = self.write_jsonl("transcript.jsonl", [
            {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"}])
        p = {"conversationId": "c6", "cwd": str(self.dir), "transcriptPath": str(t), "lastUserInput": "hi"}
        out, entry = hook.run("antigravity", "prompt", json.dumps(p).encode("utf-8"))
        self.assertIn("error", entry)
        self.assertIn("skinsuit hook error", out["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"])
        out, entry = hook.run("antigravity", "prompt", json.dumps({**p, "invocationNum": 1}).encode("utf-8"))
        self.assertEqual(out, {})
        self.assertTrue(entry["skipped"])

    def test_replay_on_blocking_stop_preserves_live_latch_and_reproduces_hits(self):
        (self.dir / "config" / "skinsuit").mkdir(parents=True)
        (self.dir / "config" / "skinsuit" / "config.json").write_text('{"gate": "block"}', encoding="utf-8")
        hit_text = "The class serves as a base for the parser, and the tests of the module use it for the checks."
        t = self.write_jsonl(
            "transcript.jsonl",
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": hit_text},
            ],
        )
        stop_raw = json.dumps(
            {
                "conversationId": "c2",
                "cwd": str(self.dir),
                "transcriptPath": str(t),
                "terminationReason": "NO_TOOL_CALL",
                "lastUserInput": "write",
            }
        ).encode("utf-8")
        live_out, live_entry = hook.run("antigravity", "reply", stop_raw)
        self.assertEqual(live_out["decision"], "continue")
        self.assertEqual(live_entry["block"], 1)
        state_path = self.dir / "state" / "skinsuit" / "antigravity" / "c2.json"
        live_state = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(live_state["blocked_step"], 1)

        rep_out, rep_entry = hook.run("antigravity", "reply", stop_raw, replay=True)
        self.assertEqual(rep_out["decision"], "continue")
        self.assertEqual(rep_entry["hits"], 1)
        self.assertEqual(json.loads(state_path.read_text(encoding="utf-8")), live_state)


class AntigravityEditExtractionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.proj = self.root / "proj"
        self.proj.mkdir()
        self.journal = self.root / "state" / "ag1.edits"

    def payload(self, name, args, **extra):
        return {"conversationId": "ag1", "cwd": str(self.proj), "toolCall": {"id": "t1", "name": name, "args": args}, **extra}

    def test_write_file_create_overwrite_blank_and_append(self):
        notes = self.proj / "notes.md"
        notes.write_text("# Title\n\nAlpha line.\n", encoding="utf-8")
        self.assertEqual(
            antigravity.added(self.payload("write_file", {"Path": "notes.md", "Content": "# Title\n\nAlpha line.\n"})),
            [("notes.md", ["# Title", "", "Alpha line.", ""])],
        )
        # Blank-only content records 0 lines in edits.record.
        self.assertEqual(
            edits.record(str(self.proj), antigravity.added(self.payload("write_file", {"Path": "notes.md", "Content": "   \n\n"})), self.journal),
            0,
        )
        # Mid-line append without leading newline reconstructs the completed last line.
        notes.write_bytes(b"The class serves as a base.\r\n")
        self.assertEqual(
            antigravity.added(self.payload("write_file", {"Path": "notes.md", "Content": "serves as a base.\r\n", "Append": True})),
            [("notes.md", ["The class serves as a base.", ""])],
        )
        # Newline-started append excludes the existing previous line.
        notes.write_text("First line.\nSecond line.\n", encoding="utf-8")
        self.assertEqual(
            antigravity.added(self.payload("write_file", {"Path": "notes.md", "Content": "\nSecond line.\n", "Append": True})),
            [("notes.md", ["Second line.", ""])],
        )

    def test_edit_file_single_edits_array_and_missing_keys(self):
        single = self.payload(
            "edit_file",
            {"Path": "notes.md", "Target": "alpha\nbeta\ngamma", "Replacement": "alpha\nbeta two\ngamma"},
        )
        self.assertEqual(antigravity.added(single), [("notes.md", ["beta two"])])

        multi = self.payload(
            "edit_file",
            {
                "Path": "notes.md",
                "Edits": [
                    {"Target": "one\ntwo", "Replacement": "one\ntwo updated"},
                    {"Target": "three", "Replacement": "three\nfour"},
                ],
            },
        )
        self.assertEqual(antigravity.added(multi), [("notes.md", ["two updated", "four"])])

        # Missing Target or Replacement must NOT default to "".
        missing = self.payload("edit_file", {"Path": "notes.md", "Target": "alpha"})
        self.assertEqual(antigravity.added(missing), [])

    def test_edit_file_partial_line_expansion_crlf_unrelated_line_and_ambiguity(self):
        notes = self.proj / "notes.md"
        # Fragment "serves as" also exists as its own unrelated full line on line 3;
        # full replacement "serves as a" is unique on line 1 (CRLF bytes).
        notes.write_bytes(b"The class serves as a base.\r\nOther line.\r\nserves as\r\n")
        got = antigravity.added(
            self.payload("edit_file", {"Path": "notes.md", "Target": "is a", "Replacement": "serves as a"})
        )
        self.assertEqual(got, [("notes.md", ["The class serves as a base."])])

        # Ambiguous match across two different lines falls back to payload diff without guessing.
        notes.write_text("First serves as one.\nSecond serves as two.\n", encoding="utf-8")
        ambig = antigravity.added(
            self.payload("edit_file", {"Path": "notes.md", "Target": "is", "Replacement": "serves as"})
        )
        self.assertEqual(ambig, [("notes.md", ["serves as"])])

    def test_error_outside_workspace_and_unknown_tool(self):
        outside = self.root / "outside.md"
        outside.write_text("The class serves as a base.\n", encoding="utf-8")
        out_payload = self.payload("edit_file", {"Path": str(outside), "Target": "is", "Replacement": "serves as"})
        # Outside workspace: must NOT read disk file to expand, and edits.record records 0.
        self.assertEqual(antigravity.added(out_payload), [(str(outside), ["serves as"])])
        self.assertEqual(edits.record(str(self.proj), antigravity.added(out_payload), self.journal), 0)

        # A failed call adds no line, even when it has no tool name.
        failed = {"conversationId": "ag1", "cwd": str(self.proj), "error": "exit status 1", "toolCall": {}}
        self.assertEqual(antigravity.added(failed), [])

        # An unknown tool raises ValueError in added, and hook.run returns {} and logs the error.
        unknown = self.payload("run_command", {"CommandLine": "echo hi"})
        with self.assertRaises(ValueError):
            antigravity.added(unknown)
        names = {"XDG_STATE_HOME": "state", "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data"}
        with mock.patch.dict(os.environ, {k: str(self.root / v) for k, v in names.items()}):
            out, entry = hook.run("antigravity", "edit", json.dumps(unknown).encode("utf-8"))
        self.assertEqual(out, {})
        self.assertIn("the edit hook of antigravity got the tool 'run_command'", entry["error"])


if __name__ == "__main__":
    unittest.main()
