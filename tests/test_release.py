"""scripts/release.py: the archive, the runtime id, the release file and its check."""

import contextlib
import io
import json
import os
import pathlib
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import release  # noqa: E402

ENV = {
    "GITHUB_REPOSITORY": "owner/repo",
    "MODEL_ID": "ab" * 32,
    "MODEL_SHA256": "cd" * 32,
    "WORDNET_SHA256": "ef" * 32,
}


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, ENV)
        patch.start()
        self.addCleanup(patch.stop)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = release.main([str(a) for a in argv])
        return code, out.getvalue()

    def archives(self):
        """Five runtimes, each archive in self.dir/archives, and the arguments that write their release file."""
        (self.dir / "archives").mkdir()
        args = []
        for number, target in enumerate(release.TARGETS):
            id = f"{number:x}" * 64
            archive = self.dir / "archives" / f"{id}.tar.gz"
            archive.write_bytes(f"runtime {target}".encode())
            args += ["--runtime", target, id, release.sha256(archive)]
        return args

    def test_pack_keeps_the_children_relative_sorted_and_copies_symlinks(self):
        src = self.dir / "src"
        (src / "b").mkdir(parents=True)
        (src / "b" / "f").write_text("x")
        (src / "a").write_text("y")
        (src / "link").symlink_to("a")
        self.run_main("pack", src, self.dir / "out.tar.gz")
        with tarfile.open(self.dir / "out.tar.gz") as tar:
            self.assertEqual(tar.getnames(), ["a", "b", "b/f", "link"])
            self.assertTrue(tar.getmember("link").isfile())
            self.assertEqual(tar.extractfile("link").read(), b"y")

    def test_runtime_id_is_stable_and_follows_each_input(self):
        base = self.run_main("runtime-id", "Linux-x86_64", "img")[1].strip()
        self.assertRegex(base, r"\A[0-9a-f]{64}\Z")
        self.assertEqual(self.run_main("runtime-id", "Linux-x86_64", "img")[1].strip(), base)
        self.assertNotEqual(self.run_main("runtime-id", "Linux-aarch64", "img")[1].strip(), base)
        self.assertNotEqual(self.run_main("runtime-id", "Linux-x86_64", "")[1].strip(), base)
        with mock.patch.dict(os.environ, {"WORDNET_SHA256": "00" * 32}):
            self.assertNotEqual(self.run_main("runtime-id", "Linux-x86_64", "img")[1].strip(), base)

    def test_parser_json_and_check_agree(self):
        args = self.archives()
        out = self.dir / "parser.json"
        self.run_main("parser-json", out, "--version", "1.2.3", *args)
        data = json.loads(out.read_text())
        self.assertEqual(data["version"], "1.2.3")
        self.assertEqual(data["model"]["url"], f"https://github.com/owner/repo/releases/download/model-{'ab' * 4}/model.tar.gz")
        entry = data["runtime"]["Darwin-arm64"]
        self.assertEqual(entry["url"], f"https://github.com/owner/repo/releases/download/runtime-{'2' * 8}/{entry['id']}.tar.gz")
        self.assertEqual(self.run_main("check", out, self.dir / "archives"), (0, ""))

    def test_runtime_url_is_the_one_of_the_release_file(self):
        id = "12" * 32
        self.assertEqual(
            self.run_main("runtime-url", id)[1].strip(),
            f"https://github.com/owner/repo/releases/download/runtime-{'12' * 4}/{id}.tar.gz",
        )

    def test_local_gives_a_file_url_to_one_target(self):
        args = self.archives()
        out = self.dir / "parser.json"
        archive = self.dir / "local.tar.gz"
        self.run_main("parser-json", out, "--version", "1", *args, "--local", "Linux-x86_64", archive)
        data = json.loads(out.read_text())["runtime"]
        self.assertEqual(data["Linux-x86_64"]["url"], archive.resolve().as_uri())
        self.assertTrue(data["Linux-aarch64"]["url"].startswith("https://"))

    def test_pack_gives_the_same_bytes_for_the_same_files(self):
        src = self.dir / "src"
        src.mkdir()
        (src / "f").write_text("x")
        self.run_main("pack", src, self.dir / "a.tar.gz")
        os.utime(src / "f", (12345, 12345))
        self.run_main("pack", src, self.dir / "b.tar.gz")
        self.assertEqual(release.sha256(self.dir / "a.tar.gz"), release.sha256(self.dir / "b.tar.gz"))

    def test_gemini_hooks_per_shell(self):
        unix, windows = self.dir / "unix.json", self.dir / "windows.json"
        self.run_main("gemini-hooks", "Darwin-arm64", unix)
        self.run_main("gemini-hooks", "Windows_NT-x86_64", windows)
        hooks = json.loads(unix.read_text())["hooks"]
        self.assertEqual(sorted(hooks), ["AfterAgent", "AfterTool", "BeforeAgent"])
        self.assertEqual(hooks["AfterTool"][0]["matcher"], "write_file|replace")
        self.assertTrue(hooks["AfterTool"][0]["hooks"][0]["command"].endswith("hook gemini edit"))
        self.assertNotIn("matcher", hooks["AfterAgent"][0])
        entry = hooks["BeforeAgent"][0]["hooks"][0]
        self.assertEqual(entry["command"], '"$SKINSUIT_EXTENSION_ROOT/executables/Darwin-arm64/skinsuit" hook gemini prompt')
        self.assertEqual(entry["timeout"], 10000)
        self.assertEqual(entry["env"], {"SKINSUIT_EXTENSION_ROOT": "${extensionPath}"})
        entry = json.loads(windows.read_text())["hooks"]["AfterAgent"][0]["hooks"][0]
        self.assertEqual(entry["command"],
                         '& "$env:SKINSUIT_EXTENSION_ROOT\\executables\\Windows_NT-x86_64\\skinsuit.exe" hook gemini reply')

    def dist(self):
        dist = self.dir / "dist"
        for target in release.TARGETS:
            folder = dist / "executables" / target
            folder.mkdir(parents=True)
            exe = folder / release.executable(target)
            exe.write_text("exe")
            exe.chmod(0o755)
        (dist / "skills").mkdir()
        (dist / "skills" / "f").write_text("x")
        (dist / ".antigravity-plugin").mkdir()
        (dist / ".antigravity-plugin" / "plugin.json").write_text('{"name": "skinsuit"}')
        (dist / "assets").mkdir()
        (dist / "assets" / "icon.png").write_bytes(b"png")
        (dist / "hooks.json").write_text('{"skinsuit": {}}')
        return dist

    def test_assets_hold_one_target_and_check_passes(self):
        dist, out = self.dist(), self.dir / "gemini"
        out.mkdir()
        self.run_main("gemini-assets", dist, out)
        self.assertEqual(sorted(p.name for p in out.iterdir()), sorted(release.GEMINI_ASSETS))
        with tarfile.open(out / "win32.skinsuit.tar.gz") as tar:
            names = tar.getnames()
        self.assertIn("executables/Windows_NT-x86_64/skinsuit.exe", names)
        self.assertIn("hooks.json", names)
        self.assertIn("hooks/hooks.json", names)
        self.assertIn(".antigravity-plugin/plugin.json", names)
        self.assertIn("assets/icon.png", names)
        self.assertEqual([n for n in names if n.startswith("executables/") and n.count("/") == 1], ["executables/Windows_NT-x86_64"])
        args = self.archives()
        parser = self.dir / "parser.json"
        self.run_main("parser-json", parser, "--version", "1", *args)
        self.assertEqual(self.run_main("check", parser, self.dir / "archives", "--dist", dist, "--gemini", out), (0, ""))
        self.assertFalse((dist / "hooks" / "hooks.json").exists())

    def test_check_fails_on_a_dist_or_asset_that_is_wrong(self):
        dist, out = self.dist(), self.dir / "gemini"
        out.mkdir()
        self.run_main("gemini-assets", dist, out)
        parser = self.dir / "parser.json"
        self.run_main("parser-json", parser, "--version", "1", *self.archives())
        (dist / "hooks").mkdir()
        (dist / "hooks" / "hooks.json").write_text("{}")
        (dist / "executables" / "Linux-x86_64" / "skinsuit").chmod(0o644)
        (out / "linux.arm64.skinsuit.tar.gz").unlink()
        code, lines = self.run_main("check", parser, self.dir / "archives", "--dist", dist, "--gemini", out)
        self.assertEqual(code, 1)
        self.assertEqual(len(lines.splitlines()), 3, lines)

    def test_check_fails_on_a_symlink_in_dist_or_in_an_asset(self):
        dist, out = self.dist(), self.dir / "gemini"
        out.mkdir()
        self.run_main("gemini-assets", dist, out)
        parser = self.dir / "parser.json"
        self.run_main("parser-json", parser, "--version", "1", *self.archives())
        (dist / "executables" / "Darwin-arm64" / "lib").symlink_to("skinsuit")
        code, lines = self.run_main("check", parser, self.dir / "archives", "--dist", dist, "--gemini", out)
        self.assertEqual((code, lines), (1, "dist: executables/Darwin-arm64/lib is a symlink\n"))
        # The assets are built from dist, so the copy dereferences the link and the assets stay clean.
        out = self.dir / "gemini2"
        out.mkdir()
        self.run_main("gemini-assets", dist, out)
        with tarfile.open(out / "darwin.arm64.skinsuit.tar.gz") as tar:
            self.assertTrue(tar.getmember("executables/Darwin-arm64/lib").isfile())
        asset = out / "darwin.arm64.skinsuit.tar.gz"
        unpacked = self.dir / "unpacked"
        with tarfile.open(asset) as tar:
            tar.extractall(unpacked, filter="data")
        (unpacked / "executables" / "Darwin-arm64" / "other").symlink_to("skinsuit")
        with tarfile.open(asset, "w:gz") as tar:
            for child in sorted(unpacked.iterdir()):
                tar.add(child, arcname=child.name)
        (dist / "executables" / "Darwin-arm64" / "lib").unlink()
        code, lines = self.run_main("check", parser, self.dir / "archives", "--gemini", out)
        self.assertEqual((code, lines), (1, "darwin.arm64.skinsuit.tar.gz: executables/Darwin-arm64/other is a link\n"))

    def test_check_reports_each_failure(self):
        args = self.archives()
        out = self.dir / "parser.json"
        self.run_main("parser-json", out, "--version", "1", *args)
        data = json.loads(out.read_text())
        del data["runtime"]["Windows_NT-x86_64"]
        data["runtime"]["Linux-x86_64"]["url"] = "https://example.com/x.tar.gz"
        (self.dir / "archives" / f"{data['runtime']['Darwin-arm64']['id']}.tar.gz").write_bytes(b"changed")
        (self.dir / "archives" / f"{data['runtime']['Darwin-x86_64']['id']}.tar.gz").unlink()
        out.write_text(json.dumps(data))
        code, lines = self.run_main("check", out, self.dir / "archives")
        self.assertEqual(code, 1)
        self.assertEqual(len(lines.splitlines()), 4, lines)


if __name__ == "__main__":
    unittest.main()
