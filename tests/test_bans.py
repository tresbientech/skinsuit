"""Run as `python3 -m unittest discover -s tests` from the repo root."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import bans  # noqa: E402

FAMILIES = bans.load(*bans.FILES)

PASSES = [
    "The script reads the file and prints the result.",
    "The `serves as` phrase is quoted as code.",
    "> The class serves as a base.",
]


class BansTest(unittest.TestCase):
    def test_every_family_has_fixtures_and_a_language(self):
        languages = set(bans.stopwords(*bans.FILES)) | {"any"}
        for family in FAMILIES:
            with self.subTest(family["name"]):
                self.assertTrue(family["match"])
                self.assertTrue(family["clean"])
                self.assertIn(family["lang"], languages)

    def test_each_match_hits_its_family(self):
        for family in FAMILIES:
            for text in family["match"]:
                with self.subTest(family["name"], text=text):
                    self.assertTrue(bans.check(text, [family]))

    def test_each_clean_sentence_passes_its_family(self):
        for family in FAMILIES:
            for text in family["clean"]:
                with self.subTest(family["name"], text=text):
                    self.assertEqual(bans.check(text, [family]), [])

    def test_unset_contrast_is_caught(self):
        hits = bans.check("It is not a bug, it is the expected order.", FAMILIES)
        self.assertIn("negative-parallelism", [h["family"] for h in hits])

    def test_code_and_quotes_pass(self):
        for text in PASSES:
            with self.subTest(text):
                self.assertEqual(bans.check(text, FAMILIES), [])

    def test_skip_drops_the_family(self):
        self.assertEqual(bans.check("Fast — and cheap.", FAMILIES, skip={"em-dash"}), [])

    def test_keep_lines_keeps_the_line_count(self):
        text = "a\n```\nx\ny\n```\nb\n"
        self.assertEqual(bans.strip(text, keep_lines=True).count("\n"), text.count("\n"))

    def test_bullet_after_a_long_fence_keeps_its_snippet(self):
        text = "```\n" + "x\n" * 100 + "```\n- **Label:** text\n"
        hit = bans.check(text, FAMILIES)[0]
        self.assertIn("**Label:**", hit["found"])

    def test_load_concatenates_files_in_order(self):
        twice = bans.load(*bans.FILES, *bans.FILES)
        self.assertEqual(len(twice), 2 * len(FAMILIES))


if __name__ == "__main__":
    unittest.main()
