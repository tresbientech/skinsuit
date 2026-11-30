"""Run as `python3 -m unittest discover -s tests` from the repo root."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import bans  # noqa: E402

FAMILIES = bans.load(bans.BANS_FILE)

HITS = {
    "negative-parallelism": "It is not just a cache but a store.",
    "dramatic-reveal": "Here's the thing about caches.",
    "one-line-closer": "In short, it works.",
    "straw-argument": "To be clear, this is fine.",
    "vague-connection": "He is associated with the project.",
    "trailing-ing-analysis": "The cache was added, highlighting its importance.",
    "copula-substitute": "The class serves as a base.",
    "x-means-y": "A miss means a reload.",
    "bold-header-bullet": "- **Speed:** fast",
    "em-dash": "Fast — and cheap.",
    "banned-vocab": "A robust cache.",
    "cleft-emphasis": "Speed is what users want.",
    "vague-quantifier": "The cache does little.",
}

PASSES = [
    "The script reads the file and prints the result.",
    "The cookie acts as the account.",
    "Ranges 7.4 – 8.5 stay.",
    "Account linked to Google.",
    "The `serves as` phrase is quoted as code.",
    "> The class serves as a base.",
]


class BansTest(unittest.TestCase):
    def test_every_family_has_a_sample(self):
        self.assertEqual(set(HITS), {f["name"] for f in FAMILIES})

    def test_each_sample_hits_its_family(self):
        for family, text in HITS.items():
            with self.subTest(family):
                self.assertIn(family, [h["family"] for h in bans.check(text, FAMILIES)])

    def test_literal_uses_pass(self):
        for text in PASSES:
            with self.subTest(text):
                self.assertEqual(bans.check(text, FAMILIES), [])

    def test_skip_drops_the_family(self):
        self.assertEqual(bans.check(HITS["em-dash"], FAMILIES, skip={"em-dash"}), [])

    def test_keep_lines_keeps_the_line_count(self):
        text = "a\n```\nx\ny\n```\nb\n"
        self.assertEqual(bans.strip(text, keep_lines=True).count("\n"), text.count("\n"))

    def test_bullet_after_a_long_fence_keeps_its_snippet(self):
        text = "```\n" + "x\n" * 100 + "```\n- **Label:** text\n"
        hit = bans.check(text, FAMILIES)[0]
        self.assertIn("**Label:**", hit["found"])

    def test_load_concatenates_files_in_order(self):
        twice = bans.load(bans.BANS_FILE, bans.BANS_FILE)
        self.assertEqual(len(twice), 2 * len(FAMILIES))


if __name__ == "__main__":
    unittest.main()
