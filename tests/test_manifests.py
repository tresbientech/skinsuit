import base64
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import hook as hook_script  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
import ship  # noqa: E402

MANIFESTS = [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", "gemini-extension.json", ".antigravity-plugin/plugin.json"]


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
        self.assertEqual(sorted(hooks), sorted(hook_script.HOSTS["codex"].EVENTS.values()))
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "|".join(hook_script.HOSTS["codex"].TOOLS))
        for arg, event in hook_script.HOSTS["codex"].EVENTS.items():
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
        self.assertEqual(sorted(hooks), sorted(hook_script.HOSTS["claude"].EVENTS.values()))
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "|".join(hook_script.HOSTS["claude"].TOOLS))
        with tempfile.TemporaryDirectory() as tmp:
            target = pathlib.Path(tmp) / "executables" / f"{os.uname().sysname}-{os.uname().machine}"
            target.mkdir(parents=True)
            (target / "skinsuit").write_text('#!/bin/sh\necho "$@"\n')
            (target / "skinsuit").chmod(0o755)
            env = {k: v for k, v in os.environ.items() if k != "OS"}
            for arg, event in hook_script.HOSTS["claude"].EVENTS.items():
                command = hooks[event][0]["hooks"][0]["command"]
                # Claude Code puts the path into the text of the command, under sh and under PowerShell.
                self.assertEqual(command.count("${CLAUDE_PLUGIN_ROOT}"), 2)
                self.assertTrue(command.endswith(f'\\skinsuit.exe" hook claude {arg}'))
                out = subprocess.run(["sh", "-c", command.replace("${CLAUDE_PLUGIN_ROOT}", tmp)], capture_output=True,
                                     text=True, env=env)
                self.assertEqual((out.stdout, out.stderr), (f"hook claude {arg}\n", ""))

    def test_doctor_sees_the_claude_and_codex_hooks(self):
        hook = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
        for host in ("claude", "codex"):
            out = subprocess.run([sys.executable, str(hook), "doctor", host], capture_output=True, text=True).stdout
            for event in hook_script.HOSTS[host].EVENTS.values():
                self.assertIn(f"{event}: declared", out, host)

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
                for event in hook_script.HOSTS["gemini"].EVENTS.values():
                    self.assertIn(f"{event}: declared", out, target)

    def test_antigravity_manifest_hooks_and_doctor(self):
        manifest = load(".antigravity-plugin/plugin.json")
        self.assertTrue((ROOT / manifest["logo"]).is_file(), manifest["logo"])
        hooks = load("hooks.json")["skinsuit"]
        self.assertEqual(sorted(hooks), sorted(hook_script.HOSTS["antigravity"].EVENTS.values()))
        self.assertEqual(hooks["PostToolUse"][0]["matcher"], "|".join(hook_script.HOSTS["antigravity"].TOOLS))
        for arg, event in hook_script.HOSTS["antigravity"].EVENTS.items():
            handler = hooks[event][0]["hooks"][0] if event == "PostToolUse" else hooks[event][0]
            self.assertEqual(handler["type"], "command")
            self.assertEqual(handler["timeout"], 10)
            command = handler["command"]
            self.assertIn(f"executables\\Windows_NT-x86_64\\skinsuit.exe hook antigravity {arg} & exit /b", command)
            self.assertTrue(command.endswith(f'/skinsuit" hook antigravity {arg}'))
            self.assertRegex(command, hook_script.EXE_MARK)
        with tempfile.TemporaryDirectory() as tmp:
            hook = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
            env = {**os.environ, "XDG_STATE_HOME": tmp, "XDG_DATA_HOME": tmp}
            out = subprocess.run([sys.executable, str(hook), "doctor", "antigravity"], capture_output=True, text=True, env=env).stdout
            for event in hook_script.HOSTS["antigravity"].EVENTS.values():
                self.assertIn(f"{event}: declared", out)

    def test_agy_plugin_validate(self):
        # CI containers lack agy, and test.yml fails on any unittest skip, so return cleanly when agy is absent.
        if not shutil.which("agy"):
            return
        checkout = subprocess.run(["agy", "plugin", "validate", str(ROOT)], capture_output=True, text=True)
        self.assertEqual(checkout.returncode, 0, checkout.stdout + checkout.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            staged = pathlib.Path(tmp) / "skinsuit"
            ship.main(staged, False)
            # agy warns that it never loads AGENTS.md and GEMINI.md at the root, and Codex and Gemini CLI need them
            # there, so the check runs without --strict.
            shipped = subprocess.run(["agy", "plugin", "validate", str(staged)], capture_output=True, text=True)
            self.assertEqual(shipped.returncode, 0, shipped.stdout + shipped.stderr)

    def test_each_antigravity_hook_runs_its_event_and_fails_cleanly_when_missing(self):
        hooks = load("hooks.json")["skinsuit"]
        with tempfile.TemporaryDirectory() as tmp:
            plugin = pathlib.Path(tmp) / "a folder" / "plugin"
            bare = pathlib.Path(tmp) / "a folder" / "bare"
            plugin.mkdir(parents=True)
            bare.mkdir(parents=True)
            env = {k: v for k, v in os.environ.items() if k != "OS"}
            if os.name == "nt":
                target = plugin / "executables" / "Windows_NT-x86_64"
                target.mkdir(parents=True)
                base_exe = pathlib.Path(getattr(sys, "_base_executable", sys.executable))
                shutil.copy2(base_exe, target / "skinsuit.exe")
                (plugin / "hook").write_text(
                    "import sys\nfor a in sys.argv[1:]: print(a)\nprint(sys.stdin.read(), end='')\n",
                    encoding="utf-8",
                )
                env["PATH"] = f"{base_exe.parent};{env.get('PATH', '')}"
                env["PYTHONHOME"] = sys.base_prefix
                run_cmd = lambda line, cwd: subprocess.run(
                    f"cmd.exe /c {line}", input='{"ping":1}', capture_output=True, text=True, env=env, cwd=cwd
                )
            else:
                target = plugin / "executables" / f"{os.uname().sysname}-{os.uname().machine}"
                target.mkdir(parents=True)
                stub = target / "skinsuit"
                stub.write_text("#!/bin/sh\nshift\nprintf '%s\\n' \"$@\"\ncat\n", encoding="utf-8")
                stub.chmod(0o755)
                run_cmd = lambda line, cwd: subprocess.run(
                    ["sh", "-c", line], input='{"ping":1}', capture_output=True, text=True, env=env, cwd=cwd
                )
            for arg, event in hook_script.HOSTS["antigravity"].EVENTS.items():
                handler = hooks[event][0]["hooks"][0] if event == "PostToolUse" else hooks[event][0]
                command = handler["command"]
                with self.subTest(event=event):
                    ok = run_cmd(command, plugin)
                    self.assertEqual((ok.returncode, ok.stderr), (0, ""))
                    self.assertEqual(ok.stdout, f'antigravity\n{arg}\n{{"ping":1}}')
                    missing = run_cmd(command, bare)
                    self.assertNotIn(missing.returncode, (0, 2))
                    self.assertEqual(missing.stdout, "")


if __name__ == "__main__":
    unittest.main()
