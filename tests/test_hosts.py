"""The payloads of the session, reply and prompt events below are copied from the
docs of each host on 2026-11-30, not recorded from a live host. Each group of edit
payloads names its source."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
sys.path.insert(0, str(HOOK.parent))
import hook as hook_script  # noqa: E402
# A folder to use as XDG_DATA_HOME that has skinsuit/parser/installed.json and the parts: a local build of the
# parser runtime and its model. The tests that run the parser skip when it is unset.
PARSER_DATA = os.environ.get("SKINSUIT_TEST_PARSER_DATA")
HIT = "The class serves as a base for the parser, and the tests of the module use it for the checks."

CODEX_STOP = {"session_id": "c1", "transcript_path": "/tmp/t.jsonl", "cwd": "/tmp", "hook_event_name": "Stop", "model": "gpt-5",
              "turn_id": "t1", "stop_hook_active": False, "last_assistant_message": HIT}
CODEX_PROMPT = {"session_id": "c1", "transcript_path": "/tmp/t.jsonl", "cwd": "/tmp", "hook_event_name": "UserPromptSubmit",
                "model": "gpt-5", "turn_id": "t2", "prompt": "next"}
CODEX_START = {"session_id": "c1", "transcript_path": "/tmp/t.jsonl", "cwd": "/tmp", "hook_event_name": "SessionStart",
               "model": "gpt-5", "source": "startup"}
GEMINI_AFTER = {"session_id": "g1", "transcript_path": "/tmp/t.json", "cwd": "/tmp", "hook_event_name": "AfterAgent",
                "timestamp": "2026-11-30T10:00:00Z", "prompt": "fix it", "prompt_response": HIT, "stop_hook_active": False}
GEMINI_BEFORE = {"session_id": "g1", "transcript_path": "/tmp/t.json", "cwd": "/tmp", "hook_event_name": "BeforeAgent",
                 "timestamp": "2026-11-30T10:01:00Z", "prompt": "next"}

# The PostToolUse payloads below were recorded from Claude Code 2.1.336 on 2026-12-04: a Write that creates
# notes.md, an Edit of it, and a Write that replaces it. The paths are set per test with `at`.
CLAUDE_BASE = {"session_id": "a1", "transcript_path": "/tmp/t.jsonl", "cwd": "/tmp", "prompt_id": "p1", "permission_mode": "auto",
               "effort": {"level": "medium"}, "hook_event_name": "PostToolUse", "duration_ms": 11}
CLAUDE_CREATE = {**CLAUDE_BASE, "tool_name": "Write", "tool_use_id": "toolu_1",
                 "tool_input": {"file_path": "notes.md", "content": "alpha\nbeta\ngamma\n"},
                 "tool_response": {"type": "create", "filePath": "notes.md", "content": "alpha\nbeta\ngamma\n", "structuredPatch": [],
                                   "originalFile": None, "userModified": False}}
CLAUDE_EDIT = {**CLAUDE_BASE, "tool_name": "Edit", "tool_use_id": "toolu_2",
               "tool_input": {"file_path": "notes.md", "old_string": "beta", "new_string": "beta two", "replace_all": False},
               "tool_response": {"filePath": "notes.md", "oldString": "beta", "newString": "beta two", "originalFile": "alpha\nbeta\ngamma\n",
                                 "structuredPatch": [{"oldStart": 1, "oldLines": 3, "newStart": 1, "newLines": 3,
                                                      "lines": [" alpha", "-beta", "+beta two", " gamma"]}],
                                 "userModified": False, "replaceAll": False}}
CLAUDE_UPDATE = {**CLAUDE_BASE, "tool_name": "Write", "tool_use_id": "toolu_3",
                 "tool_input": {"file_path": "notes.md", "content": "one\ntwo\n"},
                 "tool_response": {"type": "update", "filePath": "notes.md", "content": "one\ntwo\n",
                                   "structuredPatch": [{"oldStart": 1, "oldLines": 3, "newStart": 1, "newLines": 2,
                                                        "lines": ["-alpha", "-beta two", "-gamma", "+one", "+two"]}],
                                   "originalFile": "alpha\nbeta two\ngamma\n", "userModified": False}}
# Recorded the same day: a subagent adds agent_id and agent_type, and keeps the session_id of its parent.
CLAUDE_SUBAGENT = {**CLAUDE_CREATE, "agent_id": "a66fdcf19e39f1ae3", "agent_type": "general-purpose"}

# Recorded from Codex CLI 0.172.0 on 2026-12-04, with the ids and paths replaced: an apply_patch that adds notes.md,
# then one that updates it. The paths of a patch are relative to cwd.
CODEX_EDIT = {"session_id": "c1", "turn_id": "t1", "transcript_path": "/tmp/t.jsonl", "cwd": "/tmp", "hook_event_name": "PostToolUse",
              "model": "gpt-6.2-sol", "permission_mode": "bypassPermissions", "tool_name": "apply_patch", "tool_use_id": "exec-1",
              "tool_response": "Exit code: 0\nWall time: 0 seconds\nOutput:\nSuccess. Updated the following files:\nA notes.md\n"}
CODEX_ADD = {**CODEX_EDIT, "tool_input": {"command": "*** Begin Patch\n*** Add File: notes.md\n+alpha\n+beta\n+gamma\n*** End Patch"}}
CODEX_UPDATE = {**CODEX_EDIT, "tool_input": {"command": "*** Begin Patch\n*** Update File: notes.md\n@@\n alpha\n-beta\n+beta two\n gamma\n+delta\n*** End Patch"}}

# Built from the source of Gemini CLI at d2d10b90 (hookEventHandler.ts, write-file.ts, edit.ts): the AfterTool
# payloads of a write_file that creates notes.md, a replace in it, and a replace that creates a file. A diff is a
# createPatch of jsdiff. filePath is absolute, so a test sets it with `gemini_at`.
GEMINI_TOOL = {"session_id": "g1", "transcript_path": "/tmp/t.json", "cwd": "/tmp", "hook_event_name": "AfterTool",
               "timestamp": "2026-12-04T10:00:00Z"}
GEMINI_WRITE = {**GEMINI_TOOL, "tool_name": "write_file", "tool_input": {"file_path": "notes.md", "content": "alpha\nbeta\ngamma\n"},
                "tool_response": {"llmContent": "Successfully created and wrote to new file: /tmp/notes.md.", "returnDisplay": {
                    "fileDiff": "Index: notes.md\n===================================================================\n--- notes.md\tOriginal\n"
                                "+++ notes.md\tWritten\n@@ -0,0 +1,3 @@\n+alpha\n+beta\n+gamma\n",
                    "fileName": "notes.md", "filePath": "/tmp/notes.md", "originalContent": "", "newContent": "alpha\nbeta\ngamma\n",
                    "isNewFile": True}}}
GEMINI_REPLACE = {**GEMINI_TOOL, "tool_name": "replace", "tool_input": {"file_path": "notes.md", "old_string": "beta", "new_string": "beta two"},
                  "tool_response": {"llmContent": "Successfully modified file: /tmp/notes.md (1 replacements).", "returnDisplay": {
                      "fileDiff": "Index: notes.md\n===================================================================\n--- notes.md\tCurrent\n"
                                  "+++ notes.md\tProposed\n@@ -1,3 +1,3 @@\n alpha\n-beta\n+beta two\n gamma\n",
                      "fileName": "notes.md", "filePath": "/tmp/notes.md", "originalContent": "alpha\nbeta\ngamma\n",
                      "newContent": "alpha\nbeta two\ngamma\n", "isNewFile": False}}}
GEMINI_CREATE = {**GEMINI_TOOL, "tool_name": "replace", "tool_input": {"file_path": "notes.md", "old_string": "", "new_string": "alpha\n"},
                 "tool_response": {"llmContent": "Created new file: /tmp/notes.md with provided content.", "returnDisplay": "Created notes.md"}}
ANTIGRAVITY_START = {"conversationId": "ag1", "hookEventName": "SessionStart", "modelName": "auto"}
ANTIGRAVITY_PRE = {"conversationId": "ag1", "hookEventName": "PreInvocation", "invocationNum": 0, "initialNumSteps": 1, "lastUserInput": "hello"}
ANTIGRAVITY_STOP = {"conversationId": "ag1", "hookEventName": "Stop", "terminationReason": "NO_TOOL_CALL", "continuationActive": False, "lastUserInput": "hello"}
ANTIGRAVITY_EDIT = {"conversationId": "ag1", "hookEventName": "PostToolUse", "stepIdx": 2,
                    "toolCall": {"id": "toolu_1", "name": "write_file", "args": {"Path": "notes.md", "Content": "alpha\n"}}}


def codex_patch(text, name="notes.md"):
    """The payload of an apply_patch that adds name with the lines of text."""
    added = "".join(f"+{line}\n" for line in text.splitlines())
    return {**CODEX_EDIT, "tool_input": {"command": f"*** Begin Patch\n*** Add File: {name}\n{added}*** End Patch"}}


def gemini_at(payload, path):
    """The AfterTool payload of an edit of Gemini CLI, with its file at path."""
    display = payload["tool_response"]["returnDisplay"]
    return {**payload, "tool_input": {**payload["tool_input"], "file_path": str(path)},
            "tool_response": {**payload["tool_response"], "returnDisplay": {**display, "filePath": str(path)} if isinstance(display, dict) else display}}


def at(payload, path):
    """The payload of an edit call, with its file at path."""
    return {**payload, "tool_input": {**payload["tool_input"], "file_path": str(path)},
            "tool_response": {**payload["tool_response"], "filePath": str(path)}}



def no_download(root):
    """A data folder whose fresh lock stands for a running fetch, so that no hook starts one."""
    parser = pathlib.Path(root) / "data" / "skinsuit" / "parser"
    parser.mkdir(parents=True)
    (parser / "fetch.lock").touch()
    return str(parser.parents[1])

class HostTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.env = {**os.environ, "XDG_STATE_HOME": str(self.root / "state"), "XDG_CONFIG_HOME": str(self.root / "config"),
                    "XDG_DATA_HOME": no_download(self.root)}

    def hook(self, host, event, payload):
        payload = {**payload, "cwd": str(self.root)}
        result = subprocess.run([sys.executable, str(HOOK), host, event], input=json.dumps(payload), capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_claude_edit_payloads(self):
        notes = self.root / "notes.md"
        for payload in (CLAUDE_CREATE, CLAUDE_EDIT, CLAUDE_UPDATE, CLAUDE_SUBAGENT):
            self.assertIsNone(self.hook("claude", "edit", at(payload, notes)))
        log = [json.loads(line) for line in (self.root / "state" / "skinsuit" / "hook.log").read_text().splitlines()]
        self.assertEqual([(e.get("edits"), e.get("subagent")) for e in log], [(3, None), (1, None), (2, None), (None, True)])

    def log(self):
        return [json.loads(line) for line in (self.root / "state" / "skinsuit" / "hook.log").read_text().splitlines()]

    def remind_files(self):
        (self.root / "config" / "skinsuit").mkdir(parents=True)
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"files": "remind"}')

    def test_codex_edit_payloads(self):
        other = ("*** Begin Patch\n*** Environment ID: local\n  *** Delete File: gone.md\n*** Update File: old.md\n*** Move to: new.md\n"
                 "@@\n-one\n+two\n*** End of File\n*** Add File: notes.txt\n+three\n*** End Patch")
        # In an Update section, Codex reads an indented marker as a line of context.
        quoted = "*** Begin Patch\n*** Update File: doc.md\n@@\n *** Add File: hello.md\n+four\n*** End Patch"
        for payload in (CODEX_ADD, CODEX_UPDATE, *({**CODEX_EDIT, "tool_input": {"command": c}} for c in (other, quoted)),
                        {**CODEX_ADD, "agent_id": "x1"}):
            self.assertIsNone(self.hook("codex", "edit", payload))
        self.assertEqual([(e.get("edits"), e.get("subagent")) for e in self.log()], [(3, None), (2, None), (1, None), (1, None), (None, True)])
        [journal] = (self.root / "state" / "skinsuit" / "codex").glob("*.edits")
        names = sorted(json.loads(p.read_text())["name"] for p in journal.glob("*.json"))
        self.assertEqual(names, ["doc.md", "new.md", "notes.md", "notes.md"])
        self.assertIn("the edit hook of codex got the tool 'shell'", self.hook("codex", "edit", {**CODEX_ADD, "tool_name": "shell"})["systemMessage"])

    def test_codex_lists_the_added_lines_at_the_next_prompt(self):
        self.remind_files()
        (self.root / "notes.md").write_text(f"# Notes\n\n{HIT}\n")
        self.hook("codex", "edit", codex_patch(f"# Notes\n\n{HIT}"))
        self.assertIsNone(self.hook("codex", "reply", {**CODEX_STOP, "last_assistant_message": "Done."}))
        self.assertIn('notes.md:3: "serves as"', self.hook("codex", "prompt", CODEX_PROMPT)["hookSpecificOutput"]["additionalContext"])

    def test_gemini_edit_payloads(self):
        notes = self.root / "notes.md"
        failed = {**GEMINI_WRITE, "tool_response": {"llmContent": "x", "returnDisplay": "Error: Path not in workspace.", "error": {"message": "x"}}}
        # A write of the same text has a diff with a header and no hunk.
        display = GEMINI_WRITE["tool_response"]["returnDisplay"]
        same = {**GEMINI_WRITE, "tool_response": {**GEMINI_WRITE["tool_response"], "returnDisplay": {
            **display, "fileDiff": display["fileDiff"].split("@@")[0]}}}
        for payload in (GEMINI_WRITE, GEMINI_REPLACE, GEMINI_CREATE, failed, same):
            self.assertIsNone(self.hook("gemini", "edit", gemini_at(payload, notes)))
        self.assertEqual([e.get("edits") for e in self.log()], [3, 1, 1, 0, 0])

    def test_the_read_of_an_edit_returns_keys_of_the_record(self):
        for host, payload in (("claude", CLAUDE_SUBAGENT), ("codex", CODEX_ADD), ("gemini", GEMINI_WRITE),
                              ("antigravity", ANTIGRAVITY_EDIT)):
            found = hook_script.HOSTS[host].read("edit", payload, {})
            self.assertLessEqual(found.keys(), hook_script.RECORD.keys(), host)
            self.assertTrue(found["session"], host)

    def test_read_and_write_of_each_event_of_each_host(self):
        a1, c1, g1 = ({"session": s, "cwd": "/tmp"} for s in ("a1", "c1", "g1"))
        ag1 = {"session": "ag1", "cwd": None}
        cases = {
            "claude": {
                "session-start": ({"session_id": "a1", "source": "startup", "cwd": "/tmp"}, a1),
                "subagent-start": ({"session_id": "a1", "agent_id": "x1", "cwd": "/tmp"}, a1),
                "edit": (CLAUDE_SUBAGENT, {**a1, "subagent": True}),
                "reply": ({"session_id": "a1", "cwd": "/tmp", "last_assistant_message": HIT, "stop_hook_active": True},
                          {**a1, "reply": HIT, "again": True, "unattended": True}),
                "prompt": ({"session_id": "a1", "cwd": "/tmp", "prompt": "next"}, {**a1, "prompt": "next"}),
            },
            "codex": {
                "session-start": (CODEX_START, c1),
                "subagent-start": ({"session_id": "c1", "agent_id": "x1", "cwd": "/tmp"}, c1),
                "edit": (CODEX_ADD, c1),
                "reply": (CODEX_STOP, {**c1, "reply": HIT, "again": False, "unattended": True}),
                "prompt": (CODEX_PROMPT, {**c1, "prompt": "next"}),
            },
            "gemini": {
                "edit": (GEMINI_WRITE, g1),
                "reply": (GEMINI_AFTER, {**g1, "reply": HIT, "again": False}),
                "prompt": (GEMINI_BEFORE, {**g1, "prompt": "next"}),
            },
            "antigravity": {
                "session-start": (ANTIGRAVITY_START, ag1),
                "edit": (ANTIGRAVITY_EDIT, ag1),
                "reply": (ANTIGRAVITY_STOP, {**ag1, "prompt": "hello", "reply": None, "step": None, "again": False,
                                             "turn_ends": True}),
                "prompt": (ANTIGRAVITY_PRE, {**ag1, "prompt": "hello", "turn": 1, "turn_guessed": True}),
            },
        }
        outs = {"edit": {"note": "N"}, "reply": {"block": "B", "note": "N"}}
        steps = {"injectSteps": [{"systemMessage": {"systemMessage": "C"}},
                                 {"systemMessage": {"systemMessage": "", "metadata": {"user_markdown": "N"}}}]}
        for host, events in cases.items():
            module = hook_script.HOSTS[host]
            self.assertEqual(events.keys(), module.EVENTS.keys(), host)
            for event, (payload, record) in events.items():
                with self.subTest(host=host, event=event), mock.patch.dict(os.environ, {"CLAUDE_CODE_SESSION_ATTENDED": "0"}):
                    found = module.read(event, payload, {})
                    self.assertEqual(found, record)
                    self.assertLessEqual(found.keys(), hook_script.RECORD.keys())
                    out = outs.get(event, {"context": "C", "note": "N"})
                    if host == "antigravity":
                        want = {"edit": {}, "reply": {"decision": "continue", "reason": "B"}}.get(event, steps)
                        self.assertEqual(module.write(event, None), {})
                    else:
                        decision = "deny" if host == "gemini" else "block"
                        want = {"edit": {"systemMessage": "N"},
                                "reply": {"decision": decision, "reason": "B", "systemMessage": "N"}}.get(event, {
                            "hookSpecificOutput": {"hookEventName": module.EVENTS[event], "additionalContext": "C"},
                            "systemMessage": "N"})
                        self.assertIsNone(module.write(event, None))
                    self.assertEqual(module.write(event, out), want)

    def test_a_record_key_outside_the_record_is_logged(self):
        with mock.patch.dict(os.environ, self.env), \
                mock.patch.object(hook_script.HOSTS["claude"], "read", return_value={"session": "a1", "other": 1}):
            hook_script.run("claude", "edit", json.dumps(CLAUDE_CREATE).encode())
        self.assertEqual(self.log()[-1]["error"], "ValueError: the record of claude has the keys ['other']")

    def test_a_payload_that_fails_to_parse_stays_for_replay(self):
        out = self.hook_raw("antigravity", "prompt", "{not json")
        self.assertIn("skinsuit hook error", out["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"])
        last = self.root / "state" / "skinsuit" / "antigravity" / "last-prompt.payload"
        self.assertEqual(last.read_text(), "{not json")
        self.assertIn("JSONDecodeError", self.log()[-1]["error"])

    def test_an_antigravity_edit_without_a_workspace_is_logged(self):
        self.hook_raw("antigravity", "edit", json.dumps(ANTIGRAVITY_EDIT))
        self.assertEqual(self.log()[-1]["error"], "ValueError: the edit has no project folder, so its lines are lost")

    def test_gemini_blocks_once_per_prompt_of_the_user(self):
        (self.root / "notes.md").write_text(f"{HIT}\n")
        diff = {"fileDiff": f"--- notes.md\tOriginal\n+++ notes.md\tWritten\n@@ -0,0 +1,1 @@\n+{HIT}\n", "fileName": "notes.md"}
        write = {**GEMINI_WRITE, "tool_response": {**GEMINI_WRITE["tool_response"], "returnDisplay": diff}}
        self.hook("gemini", "edit", gemini_at(write, self.root / "notes.md"))
        done = {**GEMINI_AFTER, "prompt_response": "Done."}
        reason = self.hook("gemini", "reply", done)["reason"]
        self.assertIn('notes.md:1: "serves as"', reason)
        # The retry starts with the reason as its prompt, and a tool call during it ends on a Stop without the flag.
        self.hook("gemini", "prompt", {**GEMINI_BEFORE, "prompt": reason})
        (self.root / "other.md").write_text(f"{HIT}\n")
        self.hook("gemini", "edit", gemini_at(write, self.root / "other.md"))
        self.assertIsNone(self.hook("gemini", "reply", done))
        self.assertIn('other.md:1: "serves as"', self.hook("gemini", "prompt", GEMINI_BEFORE)["hookSpecificOutput"]["additionalContext"])
        self.hook("gemini", "edit", gemini_at(write, self.root / "notes.md"))
        self.assertEqual(self.hook("gemini", "reply", done)["decision"], "deny")

    def test_codex(self):
        self.assertIn("# skinsuit", self.hook("codex", "session-start", CODEX_START)["hookSpecificOutput"]["additionalContext"])
        self.assertIsNone(self.hook("codex", "reply", CODEX_STOP))
        out = self.hook("codex", "prompt", CODEX_PROMPT)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "UserPromptSubmit")
        self.assertIn("copula-substitute", out["additionalContext"])

    def test_gemini(self):
        self.assertIsNone(self.hook("gemini", "reply", GEMINI_AFTER))
        out = self.hook("gemini", "prompt", GEMINI_BEFORE)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], "BeforeAgent")
        self.assertIn("copula-substitute", out["additionalContext"])

    def test_gemini_blocks_with_deny(self):
        (self.root / "config" / "skinsuit").mkdir(parents=True)
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"gate": "block"}')
        self.assertEqual(self.hook("gemini", "reply", GEMINI_AFTER)["decision"], "deny")
        self.assertIsNone(self.hook("gemini", "reply", {**GEMINI_AFTER, "stop_hook_active": True}))

    def test_gemini_has_no_session_start(self):
        result = subprocess.run([sys.executable, str(HOOK), "gemini", "session-start"], input="{}", capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 2)

    def hook_raw(self, host, event, raw, cwd=None):
        result = subprocess.run([sys.executable, str(HOOK), host, event], input=raw, capture_output=True, text=True, env=self.env, cwd=cwd)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def test_antigravity_session_start_and_phase1_envelopes(self):
        out = self.hook("antigravity", "session-start", ANTIGRAVITY_START)
        steps = out["injectSteps"]
        self.assertEqual(len(steps), 1)
        self.assertIn("# skinsuit", steps[0]["systemMessage"]["systemMessage"])

        proj = self.root / "proj"
        proj.mkdir()
        (proj / "extra.md").write_text("Project rule marker.\n", encoding="utf-8")
        (proj / ".skinsuit.json").write_text('{"digest": "extra.md"}', encoding="utf-8")
        via_ws = self.hook_raw("antigravity", "session-start", json.dumps({**ANTIGRAVITY_START, "workspacePaths": [str(proj)]}))
        self.assertIn("Project rule marker.", via_ws["injectSteps"][0]["systemMessage"]["systemMessage"])

        # Missing cwd and workspacePaths must ignore the hook process cwd (which is the plugin root in Antigravity).
        no_ws = self.hook_raw("antigravity", "session-start", json.dumps(ANTIGRAVITY_START), cwd=proj)
        self.assertNotIn("Project rule marker.", no_ws["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertIn("# skinsuit", no_ws["injectSteps"][0]["systemMessage"]["systemMessage"])

        state_path = self.root / "state" / "skinsuit" / "antigravity" / "ag1.json"
        state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text('{"off": true, "pending": [], "blocked": null}', encoding="utf-8")
        self.assertEqual(self.hook("antigravity", "session-start", ANTIGRAVITY_START), {})
        state_path.write_text('{"off": false, "pending": [], "blocked": null}', encoding="utf-8")

        (self.root / "notes.md").write_text("alpha\n", encoding="utf-8")
        self.assertEqual(self.hook("antigravity", "edit", ANTIGRAVITY_EDIT), {})
        last_edit = self.log()[-1]
        self.assertEqual(last_edit.get("edits"), 1)
        self.assertNotIn("error", last_edit)

        bad_start = self.hook_raw("antigravity", "session-start", "{bad json")
        self.assertEqual(bad_start["injectSteps"][0]["systemMessage"]["systemMessage"], "")
        self.assertIn("skinsuit hook error:", bad_start["injectSteps"][0]["systemMessage"]["metadata"]["user_markdown"])
        self.assertEqual(self.hook_raw("antigravity", "reply", "{bad json"), {})
        self.assertIn("error", self.log()[-1])

    def write_agy_transcript(self, records, name="transcript.jsonl"):
        path = self.root / name
        path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        return str(path)

    def test_antigravity_reply_reminder_mid_turn_silence_and_replay(self):
        t = self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
            ]
        )
        # Turn 1 start
        self.assertEqual(self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t}), {})
        before_log = len(self.log())
        last_prompt = self.root / "state" / "skinsuit" / "antigravity" / "last-prompt.payload"
        saved_prompt = last_prompt.read_bytes()

        # Mid-turn PreInvocation must return {}, skip hook.log, and keep last-prompt.payload unchanged.
        self.assertEqual(self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "invocationNum": 2}), {})
        self.assertEqual(len(self.log()), before_log)
        self.assertEqual(last_prompt.read_bytes(), saved_prompt)

        # Turn 1 Stop with reply hit
        self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT},
            ]
        )
        self.assertEqual(self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "transcriptPath": t}), {})

        # Replay reads last-reply.payload bytes and reproduces the hit.
        last_reply = self.root / "state" / "skinsuit" / "antigravity" / "last-reply.payload"
        rep = subprocess.run(
            [sys.executable, str(HOOK), "replay", "antigravity", "reply"],
            input=last_reply.read_bytes(),
            capture_output=True,
            env=self.env,
        )
        self.assertEqual(rep.returncode, 0, rep.stderr)
        self.assertIn(b'"hits": 1', rep.stderr)

        # Turn 2 PreInvocation delivers reminder via injectSteps.
        self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT},
                {"step_index": 2, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t1"},
            ]
        )
        out = self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "lastUserInput": "next", "initialNumSteps": 3})
        self.assertIn("copula-substitute", out["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_antigravity_blocking_continuation_off_switch_and_cancel(self):
        (self.root / "config" / "skinsuit").mkdir(parents=True)
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"gate": "block"}', encoding="utf-8")
        t = self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT},
            ]
        )
        self.assertEqual(self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t}), {})
        blocked = self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "transcriptPath": t})
        self.assertEqual(blocked["decision"], "continue")
        self.assertIn("copula-substitute", blocked["reason"])

        # Continuation PreInvocation skips without draining or logging.
        before_log = len(self.log())
        self.assertEqual(self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "initialNumSteps": 3}), {})
        self.assertEqual(len(self.log()), before_log)

        # Continuation Stop with continuationActive=True allows stop cleanly.
        self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT},
                {"step_index": 3, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Fixed cleanly."},
            ]
        )
        self.assertEqual(
            self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "transcriptPath": t, "continuationActive": True}),
            {},
        )

        # Off / on switch cycle; mid-turn call after "skinsuit" must not re-inject Digest.
        self.write_agy_transcript([{"step_index": 4, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t2"}])
        self.assertEqual(self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "lastUserInput": "stop skinsuit"}), {})
        self.write_agy_transcript(
            [
                {"step_index": 4, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t2"},
                {"step_index": 5, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": HIT},
            ]
        )
        self.assertEqual(self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "transcriptPath": t}), {})
        self.write_agy_transcript([{"step_index": 6, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t3"}])
        re_on = self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "lastUserInput": "skinsuit"})
        self.assertIn("# skinsuit", re_on["injectSteps"][0]["systemMessage"]["systemMessage"])
        self.assertEqual(
            self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "transcriptPath": t, "lastUserInput": "skinsuit", "invocationNum": 2}),
            {},
        )

        # Non-normal Stop (USER_CANCELED / ERROR) never blocks and clears edit journal.
        (self.root / "notes.md").write_text(f"{HIT}\n", encoding="utf-8")
        self.assertEqual(
            self.hook(
                "antigravity",
                "edit",
                {
                    "conversationId": "ag1",
                    "hookEventName": "PostToolUse",
                    "toolCall": {"id": "t_cancel", "name": "write_file", "args": {"Path": "notes.md", "Content": f"{HIT}\n"}},
                },
            ),
            {},
        )
        journal = self.root / "state" / "skinsuit" / "antigravity" / "ag1.edits"
        self.assertTrue(list(journal.glob("*.json")))
        self.assertEqual(
            self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "transcriptPath": t, "terminationReason": "USER_CANCELED"}),
            {},
        )
        self.assertEqual(list(journal.glob("*.json")), [])
        self.assertEqual(self.log()[-1].get("termination"), "USER_CANCELED")

    def test_antigravity_edit_gate_ask_fix_and_remind(self):
        notes = self.root / "notes.md"
        t = self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Done."},
            ]
        )
        # Partial-line edit under default files="ask" -> Stop blocks with continue and shell-specific command.
        notes.write_text(f"# Notes\n\n{HIT}\n", encoding="utf-8")
        edit_call = {
            "conversationId": "ag2",
            "hookEventName": "PostToolUse",
            "toolCall": {
                "id": "t1",
                "name": "edit_file",
                "args": {"Path": str(notes), "Target": "is a base", "Replacement": "serves as a base"},
            },
        }
        self.assertEqual(self.hook("antigravity", "edit", edit_call), {})
        ask_stop = self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "conversationId": "ag2", "transcriptPath": t})
        self.assertEqual(ask_stop["decision"], "continue")
        self.assertIn('notes.md:3: "serves as"', ask_stop["reason"])
        expected_cmd = "'settings' 'files' 'fix'" if os.name == "nt" else "settings files fix"
        self.assertIn(expected_cmd, ask_stop["reason"])

        # files="fix" -> Stop blocks with fix instruction and no question.
        (self.root / "config" / "skinsuit").mkdir(parents=True, exist_ok=True)
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"files": "fix"}', encoding="utf-8")
        self.assertEqual(self.hook("antigravity", "edit", {**edit_call, "conversationId": "ag3"}), {})
        fix_stop = self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "conversationId": "ag3", "transcriptPath": t})
        self.assertEqual(fix_stop["decision"], "continue")
        self.assertIn("Fix these lines in the files", fix_stop["reason"])
        self.assertIn('notes.md:3: "serves as"', fix_stop["reason"])

        # files="remind" -> Stop returns {} and next PreInvocation delivers file:line hit via injectSteps.
        (self.root / "config" / "skinsuit" / "config.json").write_text('{"files": "remind"}', encoding="utf-8")
        write_call = {
            "conversationId": "ag4",
            "hookEventName": "PostToolUse",
            "toolCall": {"id": "t2", "name": "write_file", "args": {"Path": "notes.md", "Content": f"# Notes\n\n{HIT}\n"}},
        }
        self.assertEqual(self.hook("antigravity", "edit", write_call), {})
        self.assertEqual(self.hook("antigravity", "reply", {**ANTIGRAVITY_STOP, "conversationId": "ag4", "transcriptPath": t}), {})
        t2 = self.write_agy_transcript(
            [
                {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
                {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": "Done."},
                {"step_index": 2, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t1"},
            ]
        )
        rem = self.hook("antigravity", "prompt", {**ANTIGRAVITY_PRE, "conversationId": "ag4", "transcriptPath": t2})
        self.assertIn('notes.md:3: "serves as"', rem["injectSteps"][0]["systemMessage"]["systemMessage"])

    def test_gemini_extension_imports_the_digest(self):
        ext = json.loads((ROOT / "gemini-extension.json").read_text())
        self.assertEqual(ext["contextFileName"], "GEMINI.md")
        self.assertEqual((ROOT / "GEMINI.md").read_text().strip(), "@./skills/skinsuit/digest.md")
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists())


if __name__ == "__main__":
    unittest.main()
