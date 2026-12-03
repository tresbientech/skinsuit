import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import markers  # noqa: E402

RUN = ROOT / "evals" / "run.py"
CORPUS = ROOT / "evals" / "corpus"
MARKERS = ROOT / "skills" / "skinsuit" / "scripts" / "markers"


def corpus(*lists, folder=None):
    option = ["--folder", str(folder)] if folder else []
    return subprocess.run([sys.executable, str(RUN), "corpus", *option, *map(str, lists)], capture_output=True, text=True)


def words_of(text):
    """The printed word count of a one-file Chinese corpus."""
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        (folder / "zh-text.txt").write_text(text, encoding="utf-8")
        path = folder / "list.txt"
        path.write_text("! Family: tell\n! Phrasing: Fix it.\n! Match: a\n! Clean: b\nzzq\n", encoding="utf-8")
        result = corpus(f"zh={path}", folder=folder)
    return int(result.stdout.split()[4])


class CorpusTest(unittest.TestCase):
    def test_shipped_families_pass_with_one_line_each(self):
        result = corpus()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        pairs = [(f["name"], f["lang"]) for f in markers.load(*markers.LISTS)]
        self.assertEqual([tuple(line.split()[:2]) for line in result.stdout.splitlines()], pairs)

    def test_blocking_family_over_the_limit_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            lists = []
            for lang in ("en", "fr"):
                path = pathlib.Path(tmp) / f"{lang}-em-dash.txt"
                path.write_text((MARKERS / lang / "em-dash.txt").read_text(encoding="utf-8").replace("! Block: false", "! Block: true"), encoding="utf-8")
                lists.append(f"{lang}={path}")
            result = corpus(*lists)
        self.assertEqual(result.returncode, 1)
        over = [line for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual([tuple(line.split()[:2]) for line in over], [("em-dash", "en"), ("em-dash", "fr")])

    def test_blocking_family_without_a_corpus_fails(self):
        header = "! Family: {}\n! Phrasing: Fix it.\n{}! Match: a\n! Clean: b\n{}\n"
        with tempfile.TemporaryDirectory() as tmp:
            tell, hint = pathlib.Path(tmp) / "tell-xx.txt", pathlib.Path(tmp) / "hint-xx.txt"
            tell.write_text(header.format("tell-xx", "! Block: true\n", "zzq"), encoding="utf-8")
            hint.write_text(header.format("hint-xx", "", "qqz"), encoding="utf-8")
            result = corpus(f"xx={tell}", f"xx={hint}")
        self.assertEqual(result.returncode, 1)
        over = [tuple(line.split()[:2]) for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual(over, [("tell-xx", "xx")])

    def test_blocking_family_of_two_languages_fails_on_the_one_without_a_corpus(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "tell.txt"
            path.write_text("! Family: tell\n! Phrasing: Fix it.\n! Block: true\n! Match: a\n! Clean: b\nzzq\n", encoding="utf-8")
            result = corpus(f"en={path}", f"xx={path}")
        self.assertEqual(result.returncode, 1)
        rows = {tuple(line.split()[:2]): "OVER THE LIMIT" in line for line in result.stdout.splitlines()}
        self.assertEqual(rows, {("tell", "en"): False, ("tell", "xx"): True})

    def test_a_list_needs_its_language(self):
        result = corpus("tell.txt")
        self.assertEqual(result.returncode, 2)
        self.assertIn("is not LANG=PATH", result.stderr)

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
