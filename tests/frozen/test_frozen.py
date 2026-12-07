"""Runs the frozen executable against the Python scripts. It needs a build:

SKINSUIT_EXE=<path>/skinsuit SKINSUIT_TREE=<plugin root> python3 -m unittest discover -s tests/frozen -v

SKINSUIT_TREE has the shipped files and the build at executables/<target>/.
"""

import atexit
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import test_hosts as hosts  # noqa: E402

EXE = pathlib.Path(os.environ["SKINSUIT_EXE"])
TREE = pathlib.Path(os.environ["SKINSUIT_TREE"])
SCRIPTS = TREE / "skills" / "skinsuit" / "scripts"
CLAUDE_START = {"session_id": "a1", "source": "startup"}
CLAUDE_SUBAGENT = {"session_id": "a1", "hook_event_name": "SubagentStart", "agent_id": "s1", "agent_type": "Explore"}
CODEX_SUBAGENT = {**hosts.CODEX_START, "hook_event_name": "SubagentStart", "agent_id": "s1", "agent_type": "default"}
CLAUDE_STOP = {"session_id": "a1", "hook_event_name": "Stop", "stop_hook_active": False, "last_assistant_message": hosts.HIT}
CLAUDE_PROMPT = {"session_id": "a1", "hook_event_name": "UserPromptSubmit", "prompt": "next"}


def write_transcript(folder, reply_text):
    """Write a minimal Antigravity JSONL transcript with one user step and one model reply."""
    path = pathlib.Path(folder) / "transcript.jsonl"
    records = [
        {"step_index": 0, "source": "USER_EXPLICIT", "type": "USER_INPUT", "created_at": "t0"},
        {"step_index": 1, "source": "MODEL", "type": "PLANNER_RESPONSE", "content": reply_text},
    ]
    path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    return str(path)


_FIXTURE_DIR = pathlib.Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, _FIXTURE_DIR, ignore_errors=True)
ANTIGRAVITY_TRANSCRIPT = write_transcript(_FIXTURE_DIR, hosts.HIT)
ANTIGRAVITY_STOP = {**hosts.ANTIGRAVITY_STOP, "transcriptPath": ANTIGRAVITY_TRANSCRIPT}
ANTIGRAVITY_PRE = {**hosts.ANTIGRAVITY_PRE, "initialNumSteps": 3, "lastUserInput": "next"}
# Each host has its events in the order of a session.
SESSIONS = {
    "claude": [("session-start", CLAUDE_START), ("subagent-start", CLAUDE_SUBAGENT), ("edit", hosts.at(hosts.CLAUDE_CREATE, TREE / "notes.md")), ("reply", CLAUDE_STOP),
               ("prompt", CLAUDE_PROMPT)],
    "codex": [("session-start", hosts.CODEX_START), ("subagent-start", CODEX_SUBAGENT), ("edit", hosts.CODEX_ADD), ("reply", hosts.CODEX_STOP), ("prompt", hosts.CODEX_PROMPT)],
    "gemini": [("edit", hosts.gemini_at(hosts.GEMINI_WRITE, TREE / "notes.md")), ("reply", hosts.GEMINI_AFTER), ("prompt", hosts.GEMINI_BEFORE)],
    "antigravity": [("session-start", hosts.ANTIGRAVITY_START), ("edit", hosts.ANTIGRAVITY_EDIT), ("reply", ANTIGRAVITY_STOP), ("prompt", ANTIGRAVITY_PRE)],
}
DRAFT = "# Title\n\nThe class serves as a base for the parser, and the tests of the module use it for the checks.\n"


class Side:
    """One way to run skinsuit, with its own state, config and data folders."""

    def __init__(self, testcase, command, cwd, data=None):
        root = pathlib.Path(tempfile.mkdtemp())
        testcase.addCleanup(shutil.rmtree, root, ignore_errors=True)
        self.command, self.cwd = command, cwd
        self.env = {**os.environ, "XDG_STATE_HOME": str(root / "state"), "XDG_CONFIG_HOME": str(root / "config"),
                    "XDG_DATA_HOME": data or hosts.no_download(root)}

    def run(self, *args, stdin=""):
        return subprocess.run([*self.command, *args], input=stdin, capture_output=True, text=True, env=self.env, cwd=self.cwd)


class FrozenTest(unittest.TestCase):
    def test_hooks_print_the_json_of_the_scripts(self):
        for host, session in SESSIONS.items():
            frozen, script = Side(self, [str(EXE), "hook"], TREE), Side(self, [sys.executable, str(SCRIPTS / "hook.py")], TREE)
            for event, payload in session:
                with self.subTest(host=host, event=event):
                    stdin = json.dumps({**payload, "cwd": str(TREE)})
                    a, b = frozen.run(host, event, stdin=stdin), script.run(host, event, stdin=stdin)
                    self.assertEqual((a.returncode, a.stderr), (b.returncode, b.stderr))
                    self.assertEqual(json.loads(a.stdout) if a.stdout else None, json.loads(b.stdout) if b.stdout else None)
                    if event == "prompt":
                        self.assertIn("copula-substitute", a.stdout)

    def test_check_prints_the_hit_of_the_script(self):
        draft = pathlib.Path(tempfile.mkdtemp()) / "draft.md"
        self.addCleanup(shutil.rmtree, draft.parent, ignore_errors=True)
        draft.write_text(DRAFT, encoding="utf-8")
        a = Side(self, [str(EXE), "check"], TREE).run(str(draft))
        # -s keeps the spaCy of a developer machine out, as the frozen build has none.
        b = Side(self, [sys.executable, "-s", str(SCRIPTS / "check.py")], TREE).run(str(draft))
        self.assertEqual((a.returncode, a.stdout), (b.returncode, b.stdout))
        self.assertEqual(a.returncode, 1)
        self.assertIn("copula-substitute", a.stdout)

    @unittest.skipUnless(hosts.PARSER_DATA, "needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
    def test_check_prints_the_parser_hit_of_the_script(self):
        draft = pathlib.Path(tempfile.mkdtemp()) / "draft.md"
        self.addCleanup(shutil.rmtree, draft.parent, ignore_errors=True)
        draft.write_text("# Title\n\nThe backup file path list is long.\n", encoding="utf-8")
        a = Side(self, [str(EXE), "check"], TREE, hosts.PARSER_DATA).run(str(draft))
        b = Side(self, [sys.executable, "-s", str(SCRIPTS / "check.py")], TREE, hosts.PARSER_DATA).run(str(draft))
        self.assertEqual((a.returncode, a.stdout), (b.returncode, b.stdout))
        self.assertIn("noun-stack: file path list", a.stdout)

    @unittest.skipUnless(hosts.PARSER_DATA, "needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
    def test_a_word_list_next_to_the_executable_applies_to_the_same_runtime(self):
        copy = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, copy, ignore_errors=True)
        shutil.copytree(TREE, copy / "plugin", symlinks=True)
        draft = copy / "draft.md"
        draft.write_text("# Title\n\nThe cache sprints ahead of the loader.\n", encoding="utf-8")
        check = Side(self, [str(copy / "plugin" / EXE.relative_to(TREE)), "check"], copy, hosts.PARSER_DATA)
        self.assertNotIn("inanimate-subject", check.run(str(draft)).stdout)
        logic = copy / "plugin" / "skills" / "skinsuit" / "scripts" / "readability.py"
        source = logic.read_text(encoding="utf-8")
        logic.write_text(source.replace("ANIMATE_VERBS = {", 'ANIMATE_VERBS = {"sprint", ', 1), encoding="utf-8")
        self.assertIn("inanimate-subject: cache sprints", check.run(str(draft)).stdout)

    def test_a_marker_list_next_to_the_executable_applies_without_a_rebuild(self):
        copy = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, copy, ignore_errors=True)
        shutil.copytree(TREE, copy / "plugin", symlinks=True)
        draft = copy / "draft.md"
        draft.write_text(DRAFT + "\nThe zebrafish swims in the tank, and the keeper feeds it at noon.\n", encoding="utf-8")
        exe = copy / "plugin" / EXE.relative_to(TREE)
        check = Side(self, [str(exe), "check"], copy)
        self.assertNotIn("zebrafish", check.run(str(draft)).stdout)
        marker_list = copy / "plugin" / "skills" / "skinsuit" / "scripts" / "markers" / "en" / "test-animal.txt"
        marker_list.write_text("! Family: test-animal\n! Phrasing: Name no fish.\n! Match: A zebrafish swims.\n"
                       "! Clean: A fish swims.\nzebrafish\n", encoding="utf-8")
        self.assertIn("test-animal", check.run(str(draft)).stdout)

    def test_hook_runs_only_a_host(self):
        result = Side(self, [str(EXE)], TREE).run("hook", "doctor", "claude")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(Side(self, [str(EXE)], TREE).run("unknown").returncode, 2)

    def test_the_command_in_the_question_saves_the_answer(self):
        create = hosts.at(hosts.CLAUDE_CREATE, "notes.md")
        ag_write = {**hosts.ANTIGRAVITY_EDIT, "toolCall": {**hosts.ANTIGRAVITY_EDIT["toolCall"], "args": {"Path": "notes.md", "Content": DRAFT}}}
        turns = {"claude": ({**create, "tool_input": {**create["tool_input"], "content": DRAFT}}, CLAUDE_STOP),
                 "codex": (hosts.codex_patch(DRAFT), hosts.CODEX_STOP),
                 "antigravity": (ag_write, hosts.ANTIGRAVITY_STOP)}
        # The model of Claude Code runs the command in Bash, Git Bash on Windows, where shutil.which finds it first
        # on the PATH of CI. The models of Codex and Antigravity run it in PowerShell on Windows.
        ps_or_bash = ["powershell.exe", "-NoProfile", "-Command"] if os.name == "nt" else ["bash", "-c"]
        shells = {"claude": [shutil.which("bash"), "-c"], "codex": ps_or_bash, "antigravity": ps_or_bash}
        for host, (edit, stop) in turns.items():
            with self.subTest(host):
                side, folder = Side(self, [str(EXE), "hook", host], TREE), pathlib.Path(tempfile.mkdtemp())
                self.addCleanup(shutil.rmtree, folder, ignore_errors=True)
                (folder / "notes.md").write_text(DRAFT, encoding="utf-8")
                self.assertEqual(side.run("edit", stdin=json.dumps({**edit, "cwd": str(folder)})).returncode, 0)
                reply = {**stop, "cwd": str(folder)}
                if host == "antigravity":
                    reply["transcriptPath"] = write_transcript(folder, "Done.")
                else:
                    reply["last_assistant_message"] = "Done."
                out = side.run("reply", stdin=json.dumps(reply)).stdout
                parsed = json.loads(out)
                if host == "antigravity":
                    self.assertEqual(parsed["decision"], "continue")
                command = parsed["reason"].split("For never ask, run `")[1].split("`")[0]
                result = subprocess.run([*shells[host], command], capture_output=True, text=True, env=side.env, cwd=folder)
                self.assertEqual(result.returncode, 0, result.stderr)
                user = pathlib.Path(side.env["XDG_CONFIG_HOME"]) / "skinsuit" / "config.json"
                self.assertEqual(json.loads(user.read_text(encoding="utf-8")), {"files": "remind"})


if __name__ == "__main__":
    unittest.main()
