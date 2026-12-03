import io
import pathlib
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))
import sync_markers  # noqa: E402


def archive(members):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name, text in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(text)
            tar.addfile(info, io.BytesIO(text))
    return data.getvalue()


class SyncMarkersTest(unittest.TestCase):
    def lists(self, folder, *versions):
        paths = []
        for number, version in enumerate(versions):
            path = pathlib.Path(folder) / f"{number}.txt"
            path.write_text(f"! Family: f{number}\n" + (f"! Version: {version}\n" if version else "") + "foo\n", encoding="utf-8")
            paths.append((path, "en"))
        return paths

    def test_the_lists_give_their_one_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sync_markers.pinned(self.lists(tmp, "2026.12.03", "2026.12.03")), "2026.12.03")

    def test_two_versions_or_none_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "several versions"):
                sync_markers.pinned(self.lists(tmp, "2026.12.03", "2026.12.04"))
            with self.assertRaisesRegex(ValueError, "no `! Version:` line"):
                sync_markers.pinned(self.lists(tmp, "2026.12.03", None))

    def test_the_archive_gives_the_files_of_markers(self):
        with tempfile.TemporaryDirectory() as tmp:
            release = sync_markers.unpack(archive({"markers/en/a.txt": b"a\n", "markers/LICENSES/x.txt": b"x\n"}), pathlib.Path(tmp))
            self.assertEqual(sync_markers.files(release), {"en/a.txt": b"a\n", "LICENSES/x.txt": b"x\n"})

    def test_a_path_that_leaves_the_folder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(tarfile.FilterError):
                sync_markers.unpack(archive({"../evil.txt": b"x\n"}), pathlib.Path(tmp) / "in")

    def test_a_tag_that_is_no_date_is_refused(self):
        self.assertEqual(sync_markers.main(["main"]), 2)
        self.assertEqual(sync_markers.main([]), 2)


if __name__ == "__main__":
    unittest.main()
