"""Runs the hooks file of Gemini CLI for this target as Gemini runs it: each command under its shell, with
SKINSUIT_EXTENSION_ROOT set to the plugin tree and the payload of the event on stdin.

Needs the same environment as test_frozen.py. The Windows runner has pwsh.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

import test_frozen as frozen

SCRIPT = pathlib.Path(__file__).resolve().parents[2] / "scripts" / "release.py"
TARGET = frozen.EXE.parent.name
WINDOWS = os.name == "nt"
# Gemini appends this to a PowerShell command, so that a native program's exit code reaches it.
PWSH_SUFFIX = "; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"


def shell(command):
    if WINDOWS:
        return ["pwsh", "-NoProfile", "-NonInteractive", "-Command", command + PWSH_SUFFIX]
    return ["bash", "-c", command]


class GeminiHooksTest(unittest.TestCase):
    def test_each_command_prints_what_the_executable_prints(self):
        scratch = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, scratch, ignore_errors=True)
        hooks_file = scratch / "hooks.json"
        subprocess.run([sys.executable, str(SCRIPT), "gemini-hooks", TARGET, str(hooks_file)], check=True)
        hooks = json.loads(hooks_file.read_text(encoding="utf-8"))["hooks"]
        direct = frozen.Side(self, [str(frozen.EXE), "hook", "gemini"], frozen.TREE)
        hosted = frozen.Side(self, [], frozen.TREE)
        # The tree's variable, as Gemini sets it from ${extensionPath}.
        env = {**hosted.env, "SKINSUIT_EXTENSION_ROOT": str(frozen.TREE)}
        # The AfterAgent call comes first: its hits are what the BeforeAgent call prints.
        for event, (key, payload) in zip(("AfterAgent", "BeforeAgent"), frozen.SESSIONS["gemini"]):
            command = hooks[event][0]["hooks"][0]["command"]
            with self.subTest(event=event, command=command):
                stdin = json.dumps({**payload, "cwd": str(frozen.TREE)})
                expected = direct.run(key, stdin=stdin)
                result = subprocess.run(shell(command), input=stdin, capture_output=True, text=True, env=env, cwd=frozen.TREE)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads(result.stdout) if result.stdout else None,
                                 json.loads(expected.stdout) if expected.stdout else None)
                if key == "prompt":
                    self.assertIn("copula-substitute", result.stdout)


if __name__ == "__main__":
    unittest.main()
