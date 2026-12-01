"""Run as `python3 -m unittest discover -s tests` from the repo root."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import bans  # noqa: E402
import governed  # noqa: E402

FAMILIES = bans.load(*bans.FILES)
SETTINGS = {"families": FAMILIES, "stopwords": bans.stopwords(*bans.FILES)}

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


def find(text):
    return bans.find(*governed.flat(text), FAMILIES)


class FindTest(unittest.TestCase):
    def test_select_returns_the_language_and_any(self):
        self.assertEqual({f["lang"] for f in bans.select(FAMILIES, "fr")}, {"fr", "any"})
        self.assertEqual({f["lang"] for f in bans.select(FAMILIES, None)}, {"any"})

    def test_hit_has_its_family_line_and_start(self):
        text = "One.\n\n```\ncode\n```\nThe class serves as a base."
        (hit,) = find(text)
        self.assertEqual((hit["family"], hit["found"], hit["line"]), ("copula-substitute", "serves as", 6))
        self.assertTrue(governed.flat(text)[0][hit["start"]:].startswith("serves as"))

    def test_family_has_every_hit_in_the_order_of_the_text(self):
        hits = find("The wall stands as a border. The class serves as a base.")
        self.assertEqual([h["found"] for h in hits], ["stands as", "serves as"])

    def test_bullet_after_blank_lines_has_its_own_line(self):
        (hit,) = find("Intro.\n\n\n- **Label:** text")
        self.assertEqual((hit["family"], hit["line"]), ("bold-header-bullet", 4))
        self.assertTrue(hit["found"].startswith("- **Label:**"))

    def test_final_contrast_before_a_run_of_quote_lines(self):
        hits = find("The script runs, no guessing\n> Build log\n> Exit 0")
        self.assertEqual([h["family"] for h in hits], ["negative-parallelism"])

    def test_first_keeps_the_first_hit_of_each_family(self):
        hits = bans.first(find("Fast — and the wall stands as a border. The class serves as a base — yes."))
        self.assertEqual([(h["family"], h["found"]) for h in hits], [("copula-substitute", "stands as"), ("em-dash", "—")])

    def test_english_families_skip_a_french_reply(self):
        reply = "Le fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte."
        self.assertEqual(bans.gate(reply, SETTINGS), ("fr", []))

    def test_short_reply_runs_only_the_families_of_any_language(self):
        language, hits = bans.gate("Pushed — CI is green.", SETTINGS)
        self.assertIsNone(language)
        self.assertEqual([h["family"] for h in hits], ["em-dash"])
        self.assertEqual(bans.gate("The class serves as a base.", SETTINGS), (None, []))

    def test_scan_runs_every_family_on_a_text_with_no_language(self):
        language, hits = bans.scan("Le fichier est robust. The class serves as a base.", SETTINGS)
        self.assertIsNone(language)
        self.assertEqual([h["family"] for h in hits], ["copula-substitute", "banned-vocab"])

    def test_scan_skips_the_english_families_on_a_french_text(self):
        reply = "Le fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte."
        self.assertEqual(bans.scan(reply, SETTINGS), ("fr", []))

    def test_scan_returns_every_hit_of_a_family(self):
        text = "The hook reads the reply from the host, and it stores the hits for the next prompt of the session.\n"
        _, hits = bans.scan(text + "The wall stands as a border.\n\nThe class serves as a base.\n", SETTINGS)
        self.assertEqual([(h["found"], h["line"]) for h in hits], [("stands as", 2), ("serves as", 4)])


if __name__ == "__main__":
    unittest.main()
