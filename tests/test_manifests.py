import base64
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFESTS = [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json"]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ManifestTest(unittest.TestCase):
    def test_same_identity_everywhere(self):
        identities = {path: (load(path)["name"], load(path)["version"], load(path)["description"]) for path in MANIFESTS}
        self.assertEqual(len(set(identities.values())), 1, identities)
        markets = [load(".claude-plugin/marketplace.json")["plugins"][0], load(".agents/plugins/marketplace.json")["plugins"][0]]
        self.assertEqual({m["name"] for m in markets}, {"skinsuit"})

    def test_codex_plugin_paths_exist(self):
        codex = load(".codex-plugin/plugin.json")
        for key in ("skills", "hooks"):
            self.assertTrue((ROOT / codex[key]).exists(), codex[key])
        self.assertTrue((ROOT / load("gemini-extension.json")["contextFileName"]).is_file())

    def test_each_host_has_its_own_hooks(self):
        hooks = json.loads((ROOT / "hooks" / "codex.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), ["SessionStart", "Stop", "UserPromptSubmit"])
        for event, arg in (("SessionStart", "session-start"), ("Stop", "reply"), ("UserPromptSubmit", "prompt")):
            hook = hooks[event][0]["hooks"][0]
            self.assertTrue(hook["command"].startswith("sh -c 'exec \"$PLUGIN_ROOT/executables/"))
            self.assertTrue(hook["command"].endswith(f'/skinsuit" hook codex {arg}\''))
            # One line has to run under cmd.exe and PowerShell, so it is an encoded PowerShell command.
            encoded = hook["commandWindows"].removeprefix("powershell.exe -NoProfile -EncodedCommand ")
            self.assertEqual(base64.b64decode(encoded).decode("utf-16-le"),
                             f'& "$env:PLUGIN_ROOT\\executables\\Windows_NT-x86_64\\skinsuit.exe" hook codex {arg}')
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists())
        self.assertFalse((ROOT / "plugin.json").exists())

    def test_doctor_sees_the_codex_hooks(self):
        hook = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
        out = subprocess.run([sys.executable, str(hook), "doctor", "codex"], capture_output=True, text=True).stdout
        for event in ("SessionStart", "Stop", "UserPromptSubmit"):
            self.assertIn(f"{event}: declared", out)


if __name__ == "__main__":
    unittest.main()
