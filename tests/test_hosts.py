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

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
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

    def test_gemini_extension_imports_the_digest(self):
        ext = json.loads((ROOT / "gemini-extension.json").read_text())
        self.assertEqual(ext["contextFileName"], "GEMINI.md")
        self.assertEqual((ROOT / "GEMINI.md").read_text().strip(), "@./skills/skinsuit/digest.md")
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists())


if __name__ == "__main__":
    unittest.main()
