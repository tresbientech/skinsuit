import json
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUN = ROOT / "evals" / "run.py"
CORPUS = ROOT / "evals" / "corpus"
EN = ROOT / "skills" / "skinsuit" / "scripts" / "bans" / "en.json"


def corpus(*bans_files):
    return subprocess.run([sys.executable, str(RUN), "corpus", *map(str, bans_files)], capture_output=True, text=True)


class CorpusTest(unittest.TestCase):
    def test_shipped_families_pass_with_one_line_each(self):
        result = corpus()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        names = [f["name"] for p in sorted((EN.parent).glob("*.json")) for f in json.loads(p.read_text(encoding="utf-8"))["families"]]
        self.assertEqual([line.split()[0] for line in result.stdout.splitlines()], names)

    def test_blocking_family_over_the_limit_fails(self):
        data = json.loads(EN.read_text(encoding="utf-8"))
        for family in data["families"]:
            family["block"] = family["name"] == "em-dash"
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "en.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = corpus(path)
        self.assertEqual(result.returncode, 1)
        over = [line for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual([line.split()[0] for line in over], ["em-dash"])

    def test_blocking_family_without_a_corpus_fails(self):
        data = {"lang": "xx", "stopwords": ["xa"], "families": [
            {"name": "tell-xx", "lang": "xx", "phrasing": "Fix it.", "patterns": ["zzq"], "block": True},
            {"name": "hint-xx", "lang": "xx", "phrasing": "Fix it.", "patterns": ["qqz"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "xx.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            result = corpus(path)
        self.assertEqual(result.returncode, 1)
        over = [line.split()[0] for line in result.stdout.splitlines() if "OVER THE LIMIT" in line]
        self.assertEqual(over, ["tell-xx"])

    def test_every_file_has_its_source(self):
        sources = (CORPUS / "SOURCES.md").read_text(encoding="utf-8")
        listed = set(re.findall(r"`([a-z]+-[\w-]+\.txt)`", sources))
        self.assertEqual(listed, {p.name for p in CORPUS.glob("*.txt")})


if __name__ == "__main__":
    unittest.main()
