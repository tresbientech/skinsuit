import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
INSTALL = ROOT / "scripts" / "install.py"
OWN = b'{\n    "hooks": {\n        "Stop": [{"hooks": [{"type": "command", "command": "python3 mine.py"}]}]\n    },\n    "theme": "dark"\n}\n'


class InstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = pathlib.Path(tmp.name)
        self.env = {**os.environ, "HOME": str(self.home), "USERPROFILE": str(self.home), "CODEX_HOME": str(self.home / "codex"),
                    "XDG_STATE_HOME": str(self.home / "state")}
        self.files = {"codex": self.home / "codex" / "hooks.json", "gemini": self.home / ".gemini" / "settings.json"}

    def install(self, host, *flags):
        return subprocess.run([sys.executable, str(INSTALL), host, *flags], capture_output=True, text=True, env=self.env)

    def round_trip(self, host, original):
        path = self.files[host]
        if original is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(original)
        self.assertEqual(self.install(host).returncode, 0)
        first = path.read_bytes()
        hooks = json.loads(first)["hooks"]
        self.assertTrue(any("skills/skinsuit/scripts/hook.py" in h["command"] for gs in hooks.values() for g in gs for h in g["hooks"]))
        self.assertIn("already has", self.install(host).stdout)
        self.assertEqual(path.read_bytes(), first)
        self.assertEqual(self.install(host, "--remove").returncode, 0)
        if original is None:
            self.assertFalse(path.exists())
        else:
            self.assertEqual(path.read_bytes(), original)

    def test_round_trips(self):
        for host in self.files:
            for original in (None, OWN):
                with self.subTest(host, original=original is not None):
                    self.round_trip(host, original)

    def test_events_per_host(self):
        for host, events in (("codex", ["SessionStart", "Stop", "UserPromptSubmit"]), ("gemini", ["AfterAgent", "BeforeAgent"])):
            self.install(host)
            self.assertEqual(sorted(json.loads(self.files[host].read_bytes())["hooks"]), events)

    def test_remove_after_an_edit_keeps_the_edit(self):
        path = self.files["codex"]
        path.parent.mkdir(parents=True)
        path.write_bytes(OWN)
        self.install("codex")
        data = json.loads(path.read_bytes())
        data["model"] = "edited"
        path.write_text(json.dumps(data))
        self.install("codex", "--remove")
        self.assertEqual(json.loads(path.read_bytes()), {**json.loads(OWN), "model": "edited"})

    def test_file_with_comments_stays(self):
        path = self.files["gemini"]
        path.parent.mkdir(parents=True)
        path.write_bytes(b'{\n  // my theme\n  "theme": "dark"\n}\n')
        result = self.install("gemini")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Add these hooks by hand", result.stderr)
        self.assertEqual(path.read_bytes(), b'{\n  // my theme\n  "theme": "dark"\n}\n')

    def test_doctor_sees_the_codex_hooks(self):
        self.install("codex")
        hook = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
        out = subprocess.run([sys.executable, str(hook), "doctor", "codex"], capture_output=True, text=True, env=self.env).stdout
        self.assertIn("Stop: declared", out)


if __name__ == "__main__":
    unittest.main()
