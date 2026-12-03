import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import bans  # noqa: E402

RUN = ROOT / "evals" / "run.py"
CORPUS = ROOT / "evals" / "corpus"
BANS = ROOT / "skills" / "skinsuit" / "scripts" / "bans"


def corpus(*bans_files, folder=None):
    option = ["--folder", str(folder)] if folder else []
    return subprocess.run([sys.executable, str(RUN), "corpus", *option, *map(str, bans_files)], capture_output=True, text=True)


def words_of(text):
    """The printed word count of a one-file Chinese corpus."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        (folder / "zh-text.txt").write_text(text, encoding="utf-8")
        path = folder / "list.txt"
        path.write_text("! Family: tell\n! Lang: zh\n! Phrasing: Fix it.\n! Match: a\n! Clean: b\nzzq\n", encoding="utf-8")
        result = corpus(path, folder=folder)
    return int(result.stdout.split()[4])


class CorpusTest(unittest.TestCase):
    def test_shipped_families_pass_with_one_line_each(self):
        result = corpus()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        pairs = [(f["name"], tag) for f in bans.load(*bans.LISTS) for tag in f["lang"]]
        self.assertEqual([tuple(line.split()[:2]) for line in result.stdout.splitlines()], pairs)

    def test_blocking_family_over_the_limit_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "em-dash.txt"
            path.write_text((BANS / "em-dash.txt").read_text(encoding="utf-8").replace("! Block: false", "! Block: true"), encoding="utf-8")
            result = corpus(path)
        self.assertEqual(result.returncode, 1)
        over = [line for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual([tuple(line.split()[:2]) for line in over], [("em-dash", "en"), ("em-dash", "fr")])

    def test_blocking_family_without_a_corpus_fails(self):
        header = "! Family: {}\n! Lang: xx\n! Phrasing: Fix it.\n{}! Match: a\n! Clean: b\n{}\n"
        with tempfile.TemporaryDirectory() as tmp:
            tell, hint = pathlib.Path(tmp) / "tell-xx.txt", pathlib.Path(tmp) / "hint-xx.txt"
            tell.write_text(header.format("tell-xx", "! Block: true\n", "zzq"), encoding="utf-8")
            hint.write_text(header.format("hint-xx", "", "qqz"), encoding="utf-8")
            result = corpus(tell, hint)
        self.assertEqual(result.returncode, 1)
        over = [tuple(line.split()[:2]) for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual(over, [("tell-xx", "xx")])

    def test_blocking_family_of_two_languages_fails_on_the_one_without_a_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "tell.txt"
            path.write_text("! Family: tell\n! Lang: en, xx\n! Phrasing: Fix it.\n! Block: true\n! Match: a\n! Clean: b\nzzq\n", encoding="utf-8")
            result = corpus(path)
        self.assertEqual(result.returncode, 1)
        rows = {tuple(line.split()[:2]): "OVER THE LIMIT" in line for line in result.stdout.splitlines()}
        self.assertEqual(rows, {("tell", "en"): False, ("tell", "xx"): True})

    def test_a_script_without_spaces_counts_two_characters_as_one_word(self):
        self.assertEqual(words_of("平" * 100), 50)
        self.assertEqual(words_of("API平台"), 2)
        self.assertEqual(words_of("日本語かなカナ 日本語かなカナ"), 7)

    def test_every_file_has_its_source(self):
        sources = (CORPUS / "SOURCES.md").read_text(encoding="utf-8")
        listed = set(re.findall(r"`([a-z]+-[\w-]+\.txt)`", sources))
        self.assertEqual(listed, {p.name for p in CORPUS.glob("*.txt")})


if __name__ == "__main__":
    unittest.main()
