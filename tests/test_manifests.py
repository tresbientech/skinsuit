import base64
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import edits  # noqa: E402
import hook as hook_script  # noqa: E402

MANIFESTS = [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json"]


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ManifestTest(unittest.TestCase):
    def test_same_identity_everywhere(self):
        identities = {path: (load(path)["name"], load(path)["version"], load(path)["description"]) for path in MANIFESTS}
        self.assertEqual(len(set(identities.values())), 1, identities)
        markets = [load(".claude-plugin/marketplace.json")["plugins"][0], load(".agents/plugins/marketplace.json")["plugins"][0]]
        self.assertEqual({m["name"] for m in markets}, {"skinsuit"})

    def test_the_catalogs_point_at_dist(self):
        claude = load(".claude-plugin/marketplace.json")["plugins"][0]["source"]
        self.assertEqual(claude, {"source": "url", "url": "https://github.com/tresbientech/skinsuit.git", "ref": "dist"})
        self.assertEqual(load(".agents/plugins/marketplace.json")["plugins"][0]["source"]["ref"], "dist")

    def test_codex_plugin_paths_exist(self):
        codex = load(".codex-plugin/plugin.json")
        for key in ("skills", "hooks"):
            self.assertTrue((ROOT / codex[key]).exists(), codex[key])
        self.assertTrue((ROOT / load("gemini-extension.json")["contextFileName"]).is_file())

    def test_each_host_has_its_own_hooks(self):
        hooks = json.loads((ROOT / "hooks" / "codex.json").read_text())["hooks"]
        self.assertEqual(sorted(hooks), sorted(hook_script.HOSTS["codex"]["events"].values()))
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "|".join(edits.TOOLS["codex"]))
        for arg, event in hook_script.HOSTS["codex"]["events"].items():
            hook = hooks[event][0]["hooks"][0]
            self.assertTrue(hook["command"].startswith("sh -c 'exec \"$PLUGIN_ROOT/executables/"))
            self.assertTrue(hook["command"].endswith(f'/skinsuit" hook codex {arg}\''))
            # One line has to run under cmd.exe and PowerShell, so it is an encoded PowerShell command.
            encoded = hook["commandWindows"].removeprefix("powershell.exe -NoProfile -EncodedCommand ")
            self.assertEqual(base64.b64decode(encoded).decode("utf-16-le"),
                             f'& "$env:PLUGIN_ROOT\\executables\\Windows_NT-x86_64\\skinsuit.exe" hook codex {arg}')
        self.assertFalse((ROOT / "hooks" / "hooks.json").exists())
        self.assertFalse((ROOT / "plugin.json").exists())

    def test_each_claude_hook_runs_its_event_under_sh(self):
        hooks = load(".claude-plugin/plugin.json")["hooks"]
        self.assertEqual(sorted(hooks), sorted(hook_script.HOSTS["claude"]["events"].values()))
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "|".join(edits.TOOLS["claude"]))
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "executables" / f"{os.uname().sysname}-{os.uname().machine}"
            target.mkdir(parents=True)
            (target / "skinsuit").write_text('#!/bin/sh\necho "$@"\n')
            (target / "skinsuit").chmod(0o755)
            env = {k: v for k, v in os.environ.items() if k != "OS"}
            for arg, event in hook_script.HOSTS["claude"]["events"].items():
                command = hooks[event][0]["hooks"][0]["command"]
                # Claude Code puts the path into the text of the command, under sh and under PowerShell.
                self.assertEqual(command.count("${CLAUDE_PLUGIN_ROOT}"), 2)
                self.assertTrue(command.endswith(f'\\skinsuit.exe" hook claude {arg}'))
                out = subprocess.run(["sh", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", tmp)], capture_output=True,
                                     text=True, env=env)
                self.assertEqual((out.stdout, out.stderr), (f"hook claude {arg}\n", ""))

    def test_doctor_sees_the_codex_hooks(self):
        hook = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
        out = subprocess.run([sys.executable, str(hook), "doctor", "codex"], capture_output=True, text=True).stdout
        for event in hook_script.HOSTS["codex"]["events"].values():
            self.assertIn(f"{event}: declared", out)

    def test_doctor_sees_the_gemini_hooks_of_both_shells(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = pathlib.Path(tmp) / "tree"
            subprocess.run([sys.executable, str(ROOT / "scripts" / "ship.py"), str(tree)], check=True)
            (tree / "hooks").mkdir(exist_ok=True)
            for target in ("Linux-x86_64", "Windows_NT-x86_64"):
                subprocess.run([sys.executable, str(ROOT / "scripts" / "release.py"), "gemini-hooks", target,
                                str(tree / "hooks" / "hooks.json")], check=True)
                out = subprocess.run([sys.executable, str(tree / "skills" / "skinsuit" / "scripts" / "hook.py"), "doctor", "gemini"],
                                     capture_output=True, text=True, env={**os.environ, "XDG_STATE_HOME": tmp}).stdout
                for event in hook_script.HOSTS["gemini"]["events"].values():
                    self.assertIn(f"{event}: declared", out, target)


if __name__ == "__main__":
    unittest.main()
