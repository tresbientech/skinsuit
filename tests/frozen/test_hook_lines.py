"""Runs the hook lines of the manifests as their hosts do, with the plugin root at a path that has a space.

Needs the same environment as test_frozen.py. The Windows runner needs Git for Windows, and runs each line of
Claude Code under Git Bash and under PowerShell.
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

ROOT = frozen.TREE
TARGET = frozen.EXE.parent.name
WINDOWS = os.name == "nt"
GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"


sys.path.insert(0, str(frozen.SCRIPTS))
import hook  # noqa: E402


def lines(manifest, key):
    """The hook line of each event of a manifest, by the name of the event in the host."""
    hooks = json.loads((ROOT / manifest).read_text(encoding="utf-8"))["hooks"]
    return {event: groups[0]["hooks"][0][key] for event, groups in hooks.items()}


def antigravity_lines():
    """The hook line of each event of root hooks.json, by the name of the event in Antigravity."""
    hooks = json.loads((ROOT / "hooks.json").read_text(encoding="utf-8"))["skinsuit"]
    return {
        event: (items[0]["hooks"][0]["command"] if event == "PostToolUse" else items[0]["command"])
        for event, items in hooks.items()
    }


class HookLinesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = pathlib.Path(tempfile.mkdtemp()) / "a folder"
        cls.full, cls.bare = cls.dir / "full", cls.dir / "bare"
        shutil.copytree(ROOT, cls.full, symlinks=True)
        shutil.copytree(ROOT, cls.bare, symlinks=True, ignore=shutil.ignore_patterns("executables"))
        cls.addClassCleanup(shutil.rmtree, cls.dir.parent, ignore_errors=True)

    def runners(self):
        """Yield (host, variable, line, how to run it, use_plugin_cwd) for each line that the OS runs."""
        claude = lines(".claude-plugin/plugin.json", "command")
        codex = lines("hooks/codex.json", "commandWindows" if WINDOWS else "command")
        agy = antigravity_lines()
        if WINDOWS:
            yield "claude", "CLAUDE_PLUGIN_ROOT", claude, lambda line: [GIT_BASH, "-c", line], False
            # Claude Code puts the path into the line; the variable of the environment stands in for it here.
            yield "claude", "CLAUDE_PLUGIN_ROOT", claude, lambda line: [
                "powershell.exe", "-NoProfile", "-Command", line.replace("${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}")], False
            yield "codex", "PLUGIN_ROOT", codex, lambda line: f'cmd.exe /C "{line}"', False
            yield "codex", "PLUGIN_ROOT", codex, lambda line: f"powershell.exe -NoProfile -Command {line}", False
            yield "antigravity", "PLUGIN_ROOT", agy, lambda line: f"cmd.exe /c {line}", True
        else:
            yield "claude", "CLAUDE_PLUGIN_ROOT", claude, lambda line: ["sh", "-c", line], False
            yield "codex", "PLUGIN_ROOT", codex, lambda line: ["sh", "-c", line], False
            yield "antigravity", "PLUGIN_ROOT", agy, lambda line: ["sh", "-c", line], True

    def test_each_line_prints_the_json_of_the_executable(self):
        for host, variable, commands, command, use_plugin_cwd in self.runners():
            direct = frozen.Side(self, [str(frozen.EXE), "hook"], ROOT)
            line = frozen.Side(self, [], ROOT)
            line.env[variable] = str(self.full)
            events = hook.HOSTS[host].EVENTS
            # Each line of the manifest runs, with the payload of its event.
            self.assertEqual(sorted(commands), sorted(events[event] for event, _ in frozen.SESSIONS[host]))
            for event, payload in frozen.SESSIONS[host]:
                text = commands[events[event]]
                with self.subTest(host=host, line=text):
                    stdin = json.dumps({**payload, "cwd": str(ROOT)})
                    a = direct.run(host, event, stdin=stdin)
                    b = subprocess.run(command(text), input=stdin, capture_output=True, text=True, env=line.env,
                                       cwd=self.full if use_plugin_cwd else ROOT)
                    self.assertEqual((b.returncode, b.stderr), (a.returncode, a.stderr))
                    self.assertEqual(json.loads(b.stdout) if b.stdout else None, json.loads(a.stdout) if a.stdout else None)

    def test_a_missing_folder_neither_blocks_nor_prints(self):
        for host, variable, commands, command, use_plugin_cwd in self.runners():
            line = frozen.Side(self, [], ROOT)
            line.env[variable] = str(self.bare)
            for text in commands.values():
                with self.subTest(host=host, line=text):
                    result = subprocess.run(command(text), input="{}", capture_output=True, text=True, env=line.env,
                                            cwd=self.bare if use_plugin_cwd else ROOT)
                    # Exit code 2 blocks the prompt in Claude Code.
                    self.assertNotIn(result.returncode, (0, 2))
                    self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
