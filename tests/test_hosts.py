"""The payloads below are copied from the docs of each host on 2026-11-30, not
recorded from a live host."""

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
