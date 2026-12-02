"""The status, the paths and the install of the venv of the parser, without a download."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import parser_env  # noqa: E402


class ParserEnvTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.root = pathlib.Path(tmp.name) / "skinsuit" / "parser"
        self.root.mkdir(parents=True)

    def mark(self, name, age=0):
        path = self.root / name
        path.write_text("{}", encoding="utf-8")
        os.utime(path, (time.time() - age,) * 2)

    def make_ready(self):
        python = parser_env.python()
        python.parent.mkdir(parents=True, exist_ok=True)
        python.touch()
        (self.root / "ready").write_text(json.dumps({"build": parser_env.build_id()}))

    def test_status_follows_the_markers(self):
        self.assertEqual(parser_env.status(), "missing")
        self.mark("failed")
        self.assertEqual(parser_env.status(), "failed")
        self.mark("lock", age=parser_env.LOCK_AGE + 1)
        self.assertEqual(parser_env.status(), "failed", "a dead lock")
        self.mark("lock")
        self.assertEqual(parser_env.status(), "installing")
        self.make_ready()
        self.assertEqual(parser_env.status(), "ready")

    def test_python_of_the_venv_per_platform(self):
        # Only the os module of parser_env changes, so that pathlib keeps the paths of this system.
        for name, tail in (("nt", ("Scripts", "python.exe")), ("posix", ("bin", "python"))):
            fake = types.SimpleNamespace(name=name, environ=os.environ, path=os.path)
            with mock.patch.object(parser_env, "os", fake):
                self.assertEqual(parser_env.python(), self.root.joinpath("venv", *tail))

    def test_failed_install_writes_failed_and_frees_the_lock(self):
        error = subprocess.CalledProcessError(1, ["pip"])
        with mock.patch.object(parser_env.subprocess, "run", side_effect=error), \
                mock.patch("sys.stderr"):
            self.assertEqual(parser_env.install(), 1)
        self.assertEqual(parser_env.status(), "failed")
        self.assertIn("pip", json.loads((self.root / "failed").read_text())["error"])
        self.assertFalse((self.root / "lock").exists())

    def test_install_after_ready_downloads_nothing(self):
        self.make_ready()
        with mock.patch.object(parser_env.subprocess, "run") as run:
            self.assertEqual(parser_env.install(), 0)
        run.assert_not_called()

    def test_live_lock_stops_a_second_install(self):
        self.mark("lock")
        with mock.patch.object(parser_env.subprocess, "run") as run, mock.patch("sys.stderr"):
            self.assertEqual(parser_env.install(), 1)
        run.assert_not_called()
        self.assertTrue((self.root / "lock").exists(), "the running install keeps its lock")

    def install_without_ensurepip(self, payload):
        """Install with a venv module that has no ensurepip, and a download of payload. The commands run."""
        calls = []

        def run(cmd, **kwargs):
            calls.append(cmd)
            if cmd[2:4] == ["-m", "venv"] and "--without-pip" not in cmd:
                raise subprocess.CalledProcessError(1, cmd)

        def fetch(url, path):
            self.assertEqual(url, parser_env.PIP_ZIPAPP)
            path.write_bytes(payload)

        with mock.patch.object(parser_env.subprocess, "run", side_effect=run), \
                mock.patch.object(parser_env.urllib.request, "urlretrieve", side_effect=fetch), \
                mock.patch.object(parser_env, "PIP_SHA256", parser_env.hashlib.sha256(b"pip").hexdigest()), \
                mock.patch("sys.stderr"):
            code = parser_env.install()
        return code, calls

    def test_venv_without_ensurepip_gets_the_pinned_pip(self):
        code, calls = self.install_without_ensurepip(b"pip")
        self.assertEqual(code, 0)
        self.assertIn("--without-pip", calls[1])
        zipapp = str(self.root / f"pip-{parser_env.PIP}.pyz")
        self.assertEqual(calls[2], [str(parser_env.python()), "-I", zipapp, "install", "--quiet", f"pip=={parser_env.PIP}"])
        self.assertTrue((self.root / "ready").exists())

    def test_pip_with_a_wrong_hash_fails_the_install(self):
        code, calls = self.install_without_ensurepip(b"other code")
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 2, "nothing runs after the download")
        self.assertIn("SHA-256", json.loads((self.root / "failed").read_text())["error"])

    def test_spawn_returns_before_the_child_ends(self):
        signal = self.root / "go"
        wait = "import os, sys, time\nwhile not os.path.exists(sys.argv[1]):\n    time.sleep(0.05)"
        proc = parser_env.spawn([sys.executable, "-c", wait, signal], self.root / "log")
        self.assertIsNone(proc.poll(), "the child still waits for its signal")
        signal.touch()
        self.assertEqual(proc.wait(timeout=30), 0)

    def test_spawn_on_windows_gives_the_child_no_console_window(self):
        # The python.exe of a venv is a launcher. Under DETACHED_PROCESS it has no console, so Windows opens a
        # visible one for the interpreter that it starts. The values are those of the Windows API.
        flags = {"CREATE_NO_WINDOW": 0x08000000, "CREATE_NEW_PROCESS_GROUP": 0x200, "DETACHED_PROCESS": 0x8}
        with mock.patch.object(parser_env.os, "name", "nt"), \
                mock.patch.multiple(parser_env.subprocess, create=True, **flags), \
                mock.patch.object(parser_env.subprocess, "Popen") as popen:
            parser_env.spawn(["child"], self.root / "log")
        self.assertEqual(popen.call_args.kwargs["creationflags"], 0x08000000 | 0x200)

    def test_ready_needs_the_python_and_the_build_of_the_venv(self):
        self.make_ready()
        parser_env.python().unlink()
        self.assertEqual(parser_env.status(), "missing", "the base Python of the venv is gone")
        self.make_ready()
        (self.root / "ready").write_text(json.dumps({"build": "an older build"}))
        self.assertEqual(parser_env.status(), "missing", "new requirements or a new model")

    def test_reserve_takes_a_dead_lock(self):
        self.mark("lock", age=parser_env.LOCK_AGE + 1)
        self.assertTrue(parser_env.reserve())
        self.assertLess(parser_env.age(self.root / "lock"), 60)

    @unittest.skipIf(os.name != "posix", "NLTK reads the mode bits on POSIX only")
    def test_reserve_removes_group_and_world_write(self):
        # An install made under a umask of 000 or 002 left these folders writable by others.
        for folder in (self.root.parent, self.root):
            folder.chmod(0o777)
        self.assertTrue(parser_env.reserve())
        for folder in (self.root.parent, self.root):
            self.assertEqual(folder.stat().st_mode & 0o777, 0o755, folder)

    @unittest.skipIf(os.name != "posix", "NLTK reads the mode bits on POSIX only")
    def test_reserve_creates_missing_parents_without_group_write(self):
        base = self.root.parent.parent / "new" / "share"
        old = os.umask(0o002)
        self.addCleanup(os.umask, old)
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(base)}):
            self.assertTrue(parser_env.reserve())
        for folder in (base.parent, base, base / "skinsuit", base / "skinsuit" / "parser"):
            self.assertEqual(folder.stat().st_mode & 0o022, 0, folder)

    def test_venv_with_ensurepip_installs_the_pinned_pip_and_resumes_downloads(self):
        calls = []
        with mock.patch.object(parser_env.subprocess, "run", side_effect=lambda cmd, **kw: calls.append(cmd)):
            self.assertEqual(parser_env.install(), 0)
        python = str(parser_env.python())
        self.assertEqual(calls[1], [python, "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                                    f"pip=={parser_env.PIP}"])
        downloads = [cmd for cmd in calls[2:] if cmd[2:5] == ["-m", "pip", "install"]]
        self.assertEqual(len(downloads), 2, "torch, then the requirements")
        for cmd in downloads:
            self.assertEqual(cmd[cmd.index("--resume-retries") + 1], "5")
            self.assertEqual(cmd[cmd.index("--timeout") + 1], "60")

    def test_each_step_renews_the_lock(self):
        self.mark("lock", age=parser_env.LOCK_AGE - 1)
        with mock.patch.object(parser_env.subprocess, "run"):
            parser_env.run("pip")
        self.assertEqual(parser_env.status(), "installing")
        self.assertLess(parser_env.age(self.root / "lock"), 60)

    def test_reserved_install_after_ready_frees_the_lock(self):
        self.make_ready()
        self.mark("lock")
        self.assertEqual(parser_env.install(reserved=True), 0)
        self.assertFalse((self.root / "lock").exists())

    def test_readability_names_the_families_of_parser_env(self):
        try:
            import readability
        except (ImportError, LookupError):
            self.skipTest("needs spaCy and WordNet")
        self.assertEqual(set(readability.CHECKS), set(parser_env.FAMILIES))


if __name__ == "__main__":
    unittest.main()
