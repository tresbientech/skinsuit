"""The parts of the parser: which files they are, their fetch, and the protocol of the runtime."""

import contextlib
import hashlib
import io
import json
import os
import pathlib
import shutil
import ssl
import subprocess
import sys
import tarfile
import tempfile
import time
import types
import unittest
from unittest import mock

SKILL = pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit"
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import parser_families  # noqa: E402
import parser_parts  # noqa: E402
from test_hosts import PARSER_DATA  # noqa: E402


class PartsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": tmp.name})
        patch.start()
        self.addCleanup(patch.stop)
        self.root = pathlib.Path(tmp.name) / "skinsuit" / "parser"
        self.root.mkdir(parents=True)

    def install(self, text):
        (self.root / "installed.json").write_text(text, encoding="utf-8")

    def test_missing_file_gives_none(self):
        self.assertIsNone(parser_parts.parts())

    def test_ids_name_the_runtime_and_the_model(self):
        self.install('{"runtime": "0a1f", "model": "9e"}')
        runtime, model = parser_parts.parts()
        self.assertEqual(runtime, self.root / "runtime" / "0a1f" / "skinsuit-parser")
        self.assertEqual(model, self.root / "model" / "9e")

    def test_windows_runtime_has_an_exe_name(self):
        self.install('{"runtime": "0a1f", "model": "9e"}')
        fake = types.SimpleNamespace(name="nt", environ=os.environ, path=os.path)
        with mock.patch.object(parser_parts, "os", fake):
            runtime, _ = parser_parts.parts()
        self.assertEqual(runtime.name, "skinsuit-parser.exe")

    def test_malformed_file_raises(self):
        for text in ("not json", "[]", '{"runtime": "0a"}', '{"runtime": 1, "model": "0a"}'):
            with self.subTest(text):
                self.install(text)
                with self.assertRaises((ValueError, KeyError, TypeError)):
                    parser_parts.parts()

    def test_an_id_that_is_not_lowercase_hex_raises(self):
        for bad in ("0A", "../x", "a/b", "", "0a\n", "g1"):
            for name in ("runtime", "model"):
                with self.subTest(name=name, bad=bad):
                    self.install(json.dumps({"runtime": "0a", "model": "0a", name: bad}))
                    with self.assertRaisesRegex(ValueError, f"{name} is not lowercase hex"):
                        parser_parts.parts()

    def test_command_has_the_four_paths(self):
        command = parser_parts.command((pathlib.Path("rt"), pathlib.Path("md")), "in.json", "out.json")
        self.assertEqual(command[0], pathlib.Path("rt"))
        self.assertEqual(command[1], parser_parts.root.SKILL / "scripts")
        self.assertEqual(command[2:], [pathlib.Path("md"), "in.json", "out.json"])


def pack(path, files):
    """A .tar.gz of files, a dict of entry name to bytes, with the names as given. Returns its SHA-256."""
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size, info.mode = len(data), 0o755
            tar.addfile(info, io.BytesIO(data))
    return hashlib.sha256(path.read_bytes()).hexdigest()


class FetchBase(unittest.TestCase):
    """A data folder, a release file that tests patch in, and archives that file:// URLs serve."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.dir / "data")})
        patch.start()
        self.addCleanup(patch.stop)
        self.root = self.dir / "data" / "skinsuit" / "parser"
        self.exe = parser_parts.runtime_exe("x").name
        patch = mock.patch.object(parser_parts, "RELEASE", self.dir / "parser.json")
        patch.start()
        self.addCleanup(patch.stop)

    def entry(self, id, files, sha256=None):
        archive = self.dir / f"{id}.tar.gz"
        digest = pack(archive, files)
        return {"id": id, "url": archive.as_uri(), "sha256": sha256 or digest}

    def publish(self, runtime="aa", model="bb", runtime_files=None, **kwargs):
        """Write the release file for this system. Returns the two entries."""
        entries = {
            "runtime": self.entry(runtime, runtime_files or {self.exe: b"runtime " + runtime.encode()}, **kwargs),
            "model": self.entry(model, {"config.json": b"{}"}),
        }
        release = {"version": "1.2.0", "model": entries["model"], "runtime": {parser_parts.target(): entries["runtime"]}}
        parser_parts.RELEASE.write_text(json.dumps(release), encoding="utf-8")
        return entries

    def fetch(self, **kwargs):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = parser_parts.fetch(**kwargs)
        return code, err.getvalue()

    def installed(self):
        return json.loads((self.root / "installed.json").read_text(encoding="utf-8"))

    def assert_failed_clean(self, part):
        self.assertEqual(parser_parts.status(), "failed")
        self.assertFalse((self.root / "runtime" / part).exists(), "no folder of the part")
        self.assertEqual(list(self.root.glob("staging/*")), [], "no staging folder")
        self.assertEqual(list(self.root.rglob("*.tar.gz")), [], "no archive")
        self.assertFalse((self.root / "fetch.lock").exists())
        self.assertFalse((self.root / "installed.json").exists())


class FetchTest(FetchBase):
    def test_a_fetch_installs_both_parts_and_writes_installed_json_last(self):
        self.publish()
        self.assertEqual(self.fetch(), (0, ""))
        self.assertEqual(self.installed(), {"runtime": "aa", "model": "bb"})
        self.assertEqual((self.root / "runtime" / "aa" / self.exe).read_bytes(), b"runtime aa")
        self.assertEqual((self.root / "model" / "bb" / "config.json").read_bytes(), b"{}")
        self.assertEqual(parser_parts.status(), "ready")
        self.assertEqual(parser_parts.parts(), (self.root / "runtime" / "aa" / self.exe, self.root / "model" / "bb"))
        self.assertFalse((self.root / "fetch.lock").exists())

    @unittest.skipIf(os.name != "posix", "the mode bits are POSIX")
    def test_no_downloaded_file_or_folder_is_writable_by_group_or_others(self):
        # The archive has no directory entries, so tarfile creates the subfolders itself.
        self.publish(runtime_files={self.exe: b"x", "lib/deep/data.bin": b"y"})
        old = os.umask(0o002)
        self.addCleanup(os.umask, old)
        self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(os.umask(0o002), 0o002, "the umask of the caller is back")
        for part in ("runtime/aa", "model/bb"):
            paths = [self.root / part, *(self.root / part).rglob("*")]
            self.assertGreater(len(paths), 1)
            for path in paths:
                self.assertEqual(path.stat().st_mode & 0o022, 0, path)
        self.assertEqual((self.root / "runtime" / "aa" / "lib" / "deep").stat().st_mode & 0o022, 0)
        for path in (self.root / "runtime", self.root / "model"):
            self.assertEqual(path.stat().st_mode & 0o022, 0, path)

    def test_a_wrong_sha256_fails_and_leaves_nothing(self):
        self.publish(sha256="0" * 64)
        code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertIn("SHA-256", err)
        self.assert_failed_clean("aa")

    def test_an_entry_outside_the_folder_fails_and_leaves_nothing(self):
        for name in ("../evil", "dir/../file", "a/b/../../../evil", "..\\evil", "dir\\..\\file", "/abs/file", "\\rooted",
                     "C:\\Windows\\file", "c:/file", "C:file"):
            with self.subTest(name):
                self.publish(runtime_files={self.exe: b"x", name: b"y"})
                code, err = self.fetch()
                self.assertEqual(code, 1, err)
                self.assertIn(repr(name), err)
                self.assert_failed_clean("aa")
                self.assertEqual([p.name for p in self.dir.rglob("evil")], [])
                shutil.rmtree(self.root)

    def test_a_link_out_of_the_folder_fails_and_leaves_nothing(self):
        # The "data" filter of tarfile refuses it.
        self.publish()
        archive = self.dir / "link.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            link = tarfile.TarInfo("out")
            link.type, link.linkname = tarfile.SYMTYPE, "../../elsewhere"
            tar.addfile(link)
        entry = {"id": "aa", "url": archive.as_uri(), "sha256": hashlib.sha256(archive.read_bytes()).hexdigest()}
        release = json.loads(parser_parts.RELEASE.read_text())
        release["runtime"][parser_parts.target()] = entry
        parser_parts.RELEASE.write_text(json.dumps(release))
        self.assertEqual(self.fetch()[0], 1)
        self.assert_failed_clean("aa")

    def test_a_target_missing_from_the_release_file_names_the_target(self):
        self.publish()
        release = json.loads(parser_parts.RELEASE.read_text())
        release["runtime"] = {"Plan9-mips": release["runtime"][parser_parts.target()]}
        parser_parts.RELEASE.write_text(json.dumps(release))
        code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertIn(parser_parts.target(), err)
        self.assertFalse((self.root / "installed.json").exists())
        self.assertEqual(parser_parts.status(), "failed")
        self.assertFalse(parser_parts.due(), "one failure, then a wait of RETRY")
        self.assertIn(parser_parts.target(), parser_parts.take_failure())
        self.assertFalse((self.root / "fetch.lock").exists())

    def test_an_id_that_is_not_lowercase_hex_fails_before_it_becomes_a_path(self):
        for bad in ("../x", "A1", "a/b", ""):
            with self.subTest(bad):
                self.publish(runtime="aa")
                release = json.loads(parser_parts.RELEASE.read_text())
                release["model"]["id"] = bad
                parser_parts.RELEASE.write_text(json.dumps(release))
                code, err = self.fetch()
                self.assertEqual(code, 1)
                self.assertIn("not lowercase hex", err)
                self.assertEqual(list(self.dir.glob("data/skinsuit/parser/model/*")), [])

    def test_an_unreachable_url_is_one_failure_with_one_message(self):
        entries = self.publish()
        (self.dir / "aa.tar.gz").unlink()
        code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertEqual(len(err.splitlines()), 1, err)
        self.assertIn(entries["runtime"]["url"], err)
        self.assertEqual(parser_parts.status(), "failed")
        self.assertIn(entries["runtime"]["url"], parser_parts.take_failure())
        self.assertIsNone(parser_parts.take_failure(), "one message per failure")

    def test_a_redirect_that_changes_the_scheme_fails(self):
        self.publish()

        class Response(io.BytesIO):
            def geturl(self):
                return "http://example.invalid/part.tar.gz"

        with mock.patch.object(parser_parts.urllib.request, "urlopen", return_value=Response(b"x")):
            code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertIn("changes the scheme", err)
        self.assert_failed_clean("aa")

    def test_the_download_uses_a_timeout_and_the_context_of_the_fetch(self):
        self.publish()
        real = parser_parts.urllib.request.urlopen
        with mock.patch.object(parser_parts.urllib.request, "urlopen", wraps=real) as urlopen:
            self.fetch()
        for call in urlopen.call_args_list:
            self.assertEqual(call.kwargs["timeout"], 60)
            self.assertIs(call.kwargs["context"], parser_parts.tls())

    def test_a_part_that_is_installed_is_not_downloaded_again(self):
        self.publish()
        self.fetch()
        self.publish(runtime="cc")
        real = parser_parts.urllib.request.urlopen
        with mock.patch.object(parser_parts.urllib.request, "urlopen", wraps=real) as urlopen:
            self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(urlopen.call_count, 1, "only the new runtime")
        self.assertEqual(self.installed(), {"runtime": "cc", "model": "bb"})

    def test_a_runtime_folder_without_its_executable_is_fetched_again(self):
        self.publish()
        (self.root / "runtime" / "aa").mkdir(parents=True)
        (self.root / "runtime" / "aa" / "partial").touch()
        self.assertEqual(self.fetch()[0], 0)
        self.assertEqual([p.name for p in (self.root / "runtime" / "aa").iterdir()], [self.exe])

    def test_a_denied_rename_is_tried_again(self):
        # Windows Defender scans the new files.
        self.publish()
        real, calls = os.replace, []

        def replace(src, dst):
            calls.append(dst)
            if len(calls) <= 3:
                raise PermissionError("held by a scanner")
            return real(src, dst)

        with mock.patch.object(parser_parts.os, "replace", side_effect=replace), \
                mock.patch.object(parser_parts.time, "sleep") as sleep:
            self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(sleep.call_count, 3)
        self.assertEqual(parser_parts.status(), "ready")

    def test_a_rename_that_stays_denied_fails(self):
        self.publish()
        real = os.replace

        def replace(src, dst):
            if "model" in pathlib.Path(dst).parts:
                raise PermissionError("held")
            return real(src, dst)

        with mock.patch.object(parser_parts.os, "replace", side_effect=replace), mock.patch.object(parser_parts.time, "sleep"):
            code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertIn("held", err)
        self.assertEqual(list(self.root.glob("staging/*")), [])
        self.assertFalse((self.root / "installed.json").exists())


class StatesTest(FetchBase):
    def test_a_short_read_fails_the_fetch_and_is_recorded(self):
        self.publish()
        with mock.patch.object(parser_parts.urllib.request, "urlopen", side_effect=parser_parts.http.client.IncompleteRead(b"x")):
            code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertEqual(parser_parts.status(), "failed")

    def test_missing_installing_failed_and_ready(self):
        self.publish()
        self.assertEqual(parser_parts.status(), "missing")
        self.root.mkdir(parents=True)
        lock = self.root / "fetch.lock"
        lock.touch()
        self.assertEqual(parser_parts.status(), "installing")
        old = time.time() - parser_parts.LOCK_AGE - 1
        os.utime(lock, (old, old))
        self.assertEqual(parser_parts.status(), "missing", "a dead lock")
        lock.unlink()
        parser_parts.fail("the network broke")
        self.assertEqual(parser_parts.status(), "failed")
        self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(parser_parts.status(), "ready")
        self.assertFalse((self.root / "fetch.failed").exists())

    def test_ready_needs_the_runtime_executable_and_the_ids_of_the_release(self):
        self.publish()
        self.fetch()
        (self.root / "runtime" / "aa" / self.exe).unlink()
        self.assertEqual(parser_parts.status(), "missing")
        self.fetch()
        self.assertEqual(parser_parts.status(), "ready")
        self.publish(model="dd")
        self.assertEqual(parser_parts.status(), "missing", "a new model")

    def test_a_failure_of_the_old_set_does_not_hold_back_the_new_one(self):
        self.publish()
        self.root.mkdir(parents=True)
        parser_parts.fail("the old set broke")
        self.assertEqual(parser_parts.status(), "failed")
        self.assertFalse(parser_parts.due(), "a fresh failure waits")
        self.publish(runtime="cc")
        self.assertEqual(parser_parts.status(), "missing")
        self.assertTrue(parser_parts.due(), "the new set is due at once")

    def test_a_failure_is_due_again_after_24_hours(self):
        self.publish()
        self.root.mkdir(parents=True)
        parser_parts.fail("boom")
        path = self.root / "fetch.failed"
        self.assertFalse(parser_parts.due())
        data = json.loads(path.read_text())
        path.write_text(json.dumps({**data, "time": time.time() - parser_parts.RETRY - 60}))
        self.assertTrue(parser_parts.due())

    def test_missing_is_due_and_installing_and_ready_are_not(self):
        self.publish()
        self.assertTrue(parser_parts.due())
        self.root.mkdir(parents=True)
        (self.root / "fetch.lock").touch()
        self.assertFalse(parser_parts.due())
        (self.root / "fetch.lock").unlink()
        self.fetch()
        self.assertFalse(parser_parts.due())

    def test_without_a_release_file_nothing_is_due(self):
        self.assertFalse(parser_parts.due())
        self.assertEqual(parser_parts.status(), "unreleased")

    def test_the_venv_era_names_do_not_count(self):
        self.publish()
        self.root.mkdir(parents=True)
        for name in ("lock", "failed", "ready"):
            (self.root / name).write_text("{}")
        self.assertEqual(parser_parts.status(), "missing")
        self.assertTrue(parser_parts.due())


class LockTest(FetchBase):
    def test_a_live_lock_stops_a_second_fetch(self):
        self.publish()
        self.root.mkdir(parents=True)
        (self.root / "fetch.lock").touch()
        with mock.patch.object(parser_parts.urllib.request, "urlopen") as urlopen:
            code, err = self.fetch()
        self.assertEqual(code, 1)
        self.assertIn("another fetch", err)
        urlopen.assert_not_called()
        self.assertTrue((self.root / "fetch.lock").exists(), "the running fetch keeps its lock")

    def test_a_reserved_fetch_after_ready_frees_the_lock(self):
        self.publish()
        self.fetch()
        self.assertTrue(parser_parts.reserve())
        self.assertEqual(self.fetch(reserved=True)[0], 0)
        self.assertFalse((self.root / "fetch.lock").exists())

    def test_a_reserved_fetch_frees_the_lock_after_a_failure(self):
        self.publish(sha256="0" * 64)
        self.assertTrue(parser_parts.reserve())
        self.assertEqual(self.fetch(reserved=True)[0], 1)
        self.assertFalse((self.root / "fetch.lock").exists())

    def test_each_chunk_renews_the_lock(self):
        self.publish()
        self.root.mkdir(parents=True)
        lock = self.root / "fetch.lock"
        lock.touch()
        old = time.time() - parser_parts.LOCK_AGE + 60
        os.utime(lock, (old, old))
        parser_parts.download(self.dir.joinpath("aa.tar.gz").as_uri(), self.dir / "copy")
        self.assertEqual(parser_parts.status(), "installing")
        self.assertLess(parser_parts.age(lock), 30)

    def test_reserve_takes_a_dead_lock(self):
        self.root.mkdir(parents=True)
        lock = self.root / "fetch.lock"
        lock.touch()
        old = time.time() - parser_parts.LOCK_AGE - 1
        os.utime(lock, (old, old))
        self.assertTrue(parser_parts.reserve())
        self.assertLess(parser_parts.age(lock), 60)

    @unittest.skipIf(os.name != "posix", "the mode bits are POSIX")
    def test_reserve_removes_group_and_world_write(self):
        # A fetch made under a umask of 000 or 002 left these folders writable by others.
        self.root.mkdir(parents=True)
        for folder in (self.root.parent, self.root):
            folder.chmod(0o777)
        self.assertTrue(parser_parts.reserve())
        for folder in (self.root.parent, self.root):
            self.assertEqual(folder.stat().st_mode & 0o777, 0o755, folder)

    @unittest.skipIf(os.name != "posix", "the mode bits are POSIX")
    def test_reserve_creates_missing_parents_without_group_write(self):
        base = self.dir / "new" / "share"
        old = os.umask(0o002)
        self.addCleanup(os.umask, old)
        with mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(base)}):
            self.assertTrue(parser_parts.reserve())
        for folder in (base.parent, base, base / "skinsuit", base / "skinsuit" / "parser"):
            self.assertEqual(folder.stat().st_mode & 0o022, 0, folder)


class OldSetTest(FetchBase):
    def test_parts_return_the_old_set_until_the_new_one_is_complete(self):
        self.publish()
        self.fetch()
        old = parser_parts.parts()
        self.publish(runtime="cc", model="dd")
        seen = []
        real = parser_parts.urllib.request.urlopen

        def urlopen(*args, **kwargs):
            seen.append(parser_parts.parts())
            return real(*args, **kwargs)

        with mock.patch.object(parser_parts.urllib.request, "urlopen", side_effect=urlopen):
            self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(seen, [old, old], "a download of each part")
        self.assertEqual(parser_parts.parts(), (self.root / "runtime" / "cc" / self.exe, self.root / "model" / "dd"))
        self.assertTrue(old[0].exists(), "the old runtime stays")

    def test_a_failed_fetch_keeps_the_old_set(self):
        self.publish()
        self.fetch()
        old = parser_parts.parts()
        self.publish(runtime="cc", model="dd", sha256="0" * 64)
        self.assertEqual(self.fetch()[0], 1)
        self.assertEqual(parser_parts.parts(), old)

    def test_the_venv_era_is_gone_once_the_fetch_is_ready(self):
        self.publish()
        self.root.mkdir(parents=True)
        (self.root / "venv" / "bin").mkdir(parents=True)
        (self.root / "venv" / "bin" / "python").touch()
        (self.root / "nltk_data" / "corpora").mkdir(parents=True)
        for name in ("ready", "failed", "lock", "pip-26.3.pyz"):
            (self.root / name).write_text("{}")
        self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(sorted(p.name for p in self.root.iterdir() if p.name != "staging"), ["installed.json", "model", "runtime"])

    def test_a_fetch_deletes_the_sets_that_neither_installed_json_nor_the_release_names(self):
        self.publish()
        self.fetch()
        self.publish(runtime="cc", model="dd")
        self.fetch()
        for kind, id in (("runtime", "aa"), ("model", "bb"), ("runtime", "0123"), ("model", "0123")):
            (self.root / kind / id).mkdir(exist_ok=True)
        self.publish(runtime="ee", model="ff")
        self.assertEqual(self.fetch()[0], 0)
        self.assertEqual(sorted(p.name for p in (self.root / "runtime").iterdir()), ["cc", "ee"])
        self.assertEqual(sorted(p.name for p in (self.root / "model").iterdir()), ["dd", "ff"])

    def test_the_venv_era_stays_when_the_fetch_fails(self):
        self.publish(sha256="0" * 64)
        self.root.mkdir(parents=True)
        (self.root / "venv").mkdir()
        self.fetch()
        self.assertTrue((self.root / "venv").exists())


class CommandLineTest(FetchBase):
    def test_a_script_fetches_under_python_dash_i(self):
        skill = self.dir / "skill"
        shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
        entries = self.publish()
        shutil.copy(parser_parts.RELEASE, skill / "parser.json")
        script = skill / "scripts" / "skinsuit.py"
        out = subprocess.run([sys.executable, "-I", str(script), "parser", "fetch"], capture_output=True, text=True,
                             env={**os.environ, "XDG_DATA_HOME": str(self.dir / "data")}, cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(self.installed(), {"runtime": "aa", "model": "bb"})
        self.assertEqual((self.root / "runtime" / "aa" / self.exe).read_bytes(), b"runtime aa")
        self.assertEqual(entries["model"]["id"], "bb")

    def test_an_unknown_command_prints_the_usage(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(parser_parts.main(["install"]), 2)
        self.assertIn("skinsuit parser fetch", err.getvalue())


class TlsTest(unittest.TestCase):
    def setUp(self):
        parser_parts.tls.cache_clear()
        self.addCleanup(parser_parts.tls.cache_clear)

    def paths(self, cafile=None, capath=None):
        patch = mock.patch.object(ssl, "get_default_verify_paths", return_value=types.SimpleNamespace(cafile=cafile, capath=capath))
        patch.start()
        self.addCleanup(patch.stop)

    def context(self):
        patch = mock.patch.object(ssl, "create_default_context")
        self.create = patch.start()
        self.addCleanup(patch.stop)
        return self.create.return_value

    def only(self, *existing):
        patch = mock.patch.object(parser_parts.os.path, "isfile", side_effect=lambda p: p in existing)
        patch.start()
        self.addCleanup(patch.stop)

    @unittest.skipIf(os.name == "nt", "Windows has its own store")
    def test_no_default_bundle_loads_the_first_bundle_of_the_system(self):
        self.paths()
        context = self.context()
        self.only(parser_parts.CA_FILES[1], parser_parts.CA_FILES[3])
        self.assertIs(parser_parts.tls(), context)
        context.load_verify_locations.assert_called_once_with(parser_parts.CA_FILES[1])

    @unittest.skipIf(os.name == "nt", "Windows has its own store")
    def test_no_bundle_at_all_fails_closed(self):
        self.paths()
        self.context()
        self.only()
        with self.assertRaisesRegex(OSError, "no CA bundle"):
            parser_parts.tls()

    def test_a_default_bundle_is_left_alone(self):
        for paths in ({"cafile": "/x/cert.pem"}, {"capath": "/x/certs"}):
            parser_parts.tls.cache_clear()
            with self.subTest(paths):
                self.paths(**paths)
                context = self.context()
                self.only(*parser_parts.CA_FILES)
                parser_parts.tls()
                context.load_verify_locations.assert_not_called()

    def test_windows_uses_its_store(self):
        self.paths()
        context = self.context()
        self.only(*parser_parts.CA_FILES)
        with mock.patch.object(parser_parts.os, "name", "nt"):
            parser_parts.tls()
        context.load_verify_locations.assert_not_called()

    def test_the_real_context_verifies_certificates(self):
        self.assertEqual(parser_parts.tls().verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(parser_parts.tls().check_hostname)


class SpawnTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)

    def test_spawn_returns_before_the_child_ends(self):
        signal = self.dir / "go"
        wait = "import os, sys, time\nwhile not os.path.exists(sys.argv[1]):\n    time.sleep(0.05)"
        proc = parser_parts.spawn([sys.executable, "-c", wait, signal], self.dir / "log")
        self.assertIsNone(proc.poll(), "the child still waits for its signal")
        signal.touch()
        self.assertEqual(proc.wait(timeout=30), 0)

    def test_spawn_on_windows_gives_the_child_no_console_window(self):
        # Under DETACHED_PROCESS, a child that needs a console opens a visible one. The values are those of the Windows API.
        flags = {"CREATE_NO_WINDOW": 0x08000000, "CREATE_NEW_PROCESS_GROUP": 0x200, "DETACHED_PROCESS": 0x8}
        with mock.patch.object(parser_parts.os, "name", "nt"), \
                mock.patch.multiple(parser_parts.subprocess, create=True, **flags), \
                mock.patch.object(parser_parts.subprocess, "Popen") as popen:
            parser_parts.spawn(["child"], self.dir / "log")
        self.assertEqual(popen.call_args.kwargs["creationflags"], 0x08000000 | 0x200)


@unittest.skipUnless(PARSER_DATA, "needs the parser parts: SKINSUIT_TEST_PARSER_DATA")
class RuntimeProtocolTest(unittest.TestCase):
    def test_one_object_per_text_with_the_four_families(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, {"XDG_DATA_HOME": PARSER_DATA}):
            src, out = pathlib.Path(tmp, "in.json"), pathlib.Path(tmp, "out.json")
            src.write_text(json.dumps(["The backup file path list is long.", ""]), encoding="utf-8")
            subprocess.run(parser_parts.command(parser_parts.parts(), src, out), check=True, capture_output=True)
            found = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(src.exists(), "the runtime deletes its input")
            if os.name != "nt":
                self.assertEqual(out.stat().st_mode & 0o777, 0o600)
        self.assertEqual([set(f) for f in found], [set(parser_families.FAMILIES)] * 2)
        self.assertEqual(found[0]["noun-stack"], ["file path list"])
        self.assertEqual(found[1], {family: [] for family in parser_families.FAMILIES})


if __name__ == "__main__":
    unittest.main()
