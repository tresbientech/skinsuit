"""Run as `python3 -m unittest discover -s tests` from the repo root."""

import pathlib
import re
import sys
import tempfile
import unicodedata
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import markers  # noqa: E402
import governed  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]

FAMILIES = markers.load(*markers.LISTS)
SETTINGS = {"families": FAMILIES, "exceptions": (), "stopwords": markers.STOPWORDS}

PASSES = [
    "The script reads the file and prints the result.",
    "The `serves as` phrase is quoted as code.",
    "> The class serves as a base.",
]


def find(text, families=FAMILIES):
    return markers.find(*governed.flat(text), families, ())


class MarkersTest(unittest.TestCase):
    def test_every_family_has_fixtures_and_a_language(self):
        languages = set(markers.stopwords(*markers.STOPWORDS)) | {"any"}
        for family in FAMILIES:
            with self.subTest(family["name"]):
                self.assertTrue(family["match"])
                self.assertTrue(family["clean"])
                self.assertIn(family["lang"], languages)

    def test_each_match_hits_its_family(self):
        for family in FAMILIES:
            for text in family["match"]:
                with self.subTest(family["name"], text=text):
                    self.assertTrue(find(text, [family]))

    def test_each_clean_sentence_passes_its_family(self):
        for family in FAMILIES:
            for text in family["clean"]:
                with self.subTest(family["name"], text=text):
                    self.assertEqual(find(text, [family]), [])

    def test_unset_contrast_is_caught(self):
        hits = find("It is not a bug, it is the expected order.")
        self.assertIn("negative-parallelism", [h["family"] for h in hits])

    def test_code_and_quotes_pass(self):
        for text in PASSES:
            with self.subTest(text):
                self.assertEqual(find(text), [])

    def test_bullet_after_a_long_fence_has_its_snippet_and_line(self):
        hits = find("```\n" + "x\n" * 100 + "```\n- Fast \u2014 yes\n")
        self.assertEqual([(h["family"], h["lang"], h["found"], h["line"]) for h in hits],
                         [("em-dash", "en", "\u2014", 103), ("em-dash", "fr", "\u2014", 103)])

    def test_load_concatenates_files_in_order(self):
        twice = markers.load(*markers.LISTS, *markers.LISTS)
        self.assertEqual(len(twice), 2 * len(FAMILIES))


class ShippedListsTest(unittest.TestCase):
    def names(self, text, lang="en"):
        return {hit["family"] for hit in find(text) if hit["lang"] == lang}

    def test_each_language_folder_is_found_and_gives_its_language(self):
        self.assertEqual({lang for _, lang in markers.LISTS}, {"en", "fr"})
        self.assertTrue(all(path.parent.name == lang for path, lang in markers.LISTS))
        self.assertIn(markers.MARKERS_DIR / "fr" / "marketing.txt", {path for path, _ in markers.LISTS})

    def test_an_opener_a_denial_and_a_buzzword_each_hit_their_family(self):
        names = self.names("Here is the thing: Rome did not just conquer markets, it built a seamless ecosystem.")
        self.assertLessEqual({"dramatic-reveal", "negative-parallelism", "banned-vocab"}, names)

    def test_the_uncontracted_denial_and_the_french_opener_hit(self):
        self.assertIn("negative-parallelism", self.names("The team would not merely ship it."))
        self.assertIn("dramatic-reveal", self.names("Voici le truc : le cache est vide.", "fr"))

    def test_marketing_words_hit_marketing_and_not_banned_vocab(self):
        names = self.names("Our frictionless, world-class platform empowers thought leaders.")
        self.assertIn("marketing", names)
        self.assertNotIn("banned-vocab", names)


class ReadListTest(unittest.TestCase):
    HEADER = "! Family: x\n! Phrasing: Fix it.\n! Match: a\n! Clean: b\n"

    def family(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "x.txt"
            path.write_text(text, encoding="utf-8")
            return markers.read_list(path, "en")

    def hits(self, entries, text, header=HEADER):
        return [h["found"] for h in find(text, [self.family(header + entries)])]

    def test_header_fills_the_family(self):
        family = self.family("! Family: x\n! Phrasing: Fix it.\n! Match: a\n! Match: c\n! Clean: b\nfoo\n")
        self.assertEqual({k: family[k] for k in ("name", "lang", "phrasing", "block", "match", "clean")},
                         {"name": "x", "lang": "en", "phrasing": "Fix it.", "block": False, "match": ["a", "c"], "clean": ["b"]})

    def test_a_list_has_its_group_and_the_fix_of_its_group(self):
        family = self.family(self.HEADER + "! Group: mine\n! Group phrasing: Fix the group.\nfoo\n")
        self.assertEqual((family["group"], family["group_phrasing"]), ("mine", "Fix the group."))

    def test_a_list_without_a_group_loads(self):
        family = self.family(self.HEADER + "foo\n")
        self.assertEqual((family["group"], family["group_phrasing"]), (None, None))

    def test_lang_line_fails_wherever_it_stands(self):
        for name, text in {"in the header": self.HEADER + "! Lang: en\n", "after an entry": self.HEADER + "foo\n! Lang: en\n"}.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, "Lang is not a key of a marker list"):
                    self.family(text)

    def test_the_caller_gives_the_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "x.txt"
            path.write_text(self.HEADER, encoding="utf-8")
            self.assertEqual([markers.read_list(path, lang)["lang"] for lang in ("fr", "any")], ["fr", "any"])

    def test_block_true(self):
        self.assertTrue(self.family(self.HEADER + "! Block: true\nfoo\n")["block"])

    def test_plain_word_ignores_case_and_stays_in_whole_words(self):
        self.assertEqual(self.hits("robust\n", "A Robust tool. Robustness fails. Unrobust."), ["Robust"])

    def test_phrase_matches_across_a_line_break(self):
        self.assertEqual(self.hits("deep dive\n", "A deep\ndive and a deep   dive."), ["deep dive", "deep dive"])

    def test_star_stands_for_letters_inside_a_word(self):
        self.assertEqual(self.hits("leverag*\n", "We leverage it, leveraging it, unleveraged."), ["leverage", "leveraging"])

    def test_leading_star_starts_at_a_word_and_punctuation_leaves_the_edge_open(self):
        self.assertEqual(self.hits("*ing the\nd'\n", "Using the d'abord."), ["Using the", "d'"])

    def test_leading_star_gives_one_hit_per_word(self):
        self.assertEqual(self.one("*marktführer", "Der Weltmarktführer wächst."), ["Weltmarktführer"])

    def scan(self, family, text):
        settings = {"families": [family], "exceptions": (), "stopwords": SETTINGS["stopwords"]}
        return [h["found"] for h in markers.scan(text, settings)[2]]

    def one(self, entry, text):
        return self.scan(self.family(self.HEADER + entry + "\n"), text)

    def test_scripts_and_edges_of_one_entry_lists(self):
        cases = [
            ("赋能", "平台为团队赋能。", True), ("*marktführer", "Der Weltmarktführer wächst.", True),
            ("marktführer", "Der Weltmarktführer wächst.", False), ("कि", "उसने कहा कि यह ठीक है", True),
            ("क", "उसने कहा कि यह", False), ("important", "c'est l\u2019important ici", True),
            ("d'ailleurs", "Et d\u2019ailleurs, non.", True), ("strasse", "Die Straße ist lang", True),
            ("シームレス", "これはシームレスな体験です。", True), ("ai", "\uff21\uff29 is here", True),
            ("ai", "said", False), ("istanbul", "İSTANBUL", True), ("à la fois", "c'est à la\nfois simple", True),
            ("café", "un café noir", True), ("oyun*", "oyunlarımızdan biri", True),
            ("อย่างไรก็ตาม", "ระบบทำงานได้ อย่างไรก็ตามยังมีข้อจำกัด", True),
        ]
        for entry, text, want in cases:
            with self.subTest(entry=entry, text=text):
                self.assertEqual(bool(self.one(entry, text)), want)

    def test_prolonged_sound_mark_and_iteration_mark_leave_the_edge_open(self):
        self.assertEqual(self.one("サーバー", "サーバーを再起動する"), ["サーバー"])
        self.assertEqual(self.one("人々", "人々が来た"), ["人々"])

    def test_ideograph_hits_inside_a_run_of_ideographs(self):
        self.assertEqual(self.one("〇", "一〇二"), ["〇"])

    def test_marks_cover_every_mark_of_this_python(self):
        marks = re.compile(f"[{markers.MARKS}]")
        missing = [f"U+{code:04X}" for code in range(0x20000)
                   if unicodedata.category(chr(code)) in ("Mn", "Mc") and not marks.match(chr(code))]
        self.assertEqual(missing, [])

    def test_star_stands_for_letters_and_marks_of_devanagari(self):
        self.assertEqual(self.one("कर*", "मुझे करना है"), ["करना"])

    def test_longest_entry_wins_at_one_start_across_edge_types(self):
        self.assertEqual(self.one("foo\n*foo bar", "a foo bar"), ["foo bar"])

    def test_every_start_gives_a_hit_in_the_shipped_family(self):
        family = markers.read_list(markers.MARKERS_DIR / "en" / "dramatic-reveal.txt", "en")
        self.assertEqual(self.scan(family, "I found the real answer is here."), ["found the real", "the real answer is"])

    def test_plain_line_empty_after_normalization_names_the_line(self):
        for entry in ("\u00ad", "*", "\uff0a", "@@"):
            with self.subTest(entry=entry):
                with self.assertRaisesRegex(ValueError, "line 5: the pattern matches the empty string"):
                    self.family(self.HEADER + entry + "\n")

    def test_header_line_after_the_first_plain_entry_is_a_comment(self):
        self.assertFalse(self.family(self.HEADER + "foo\n! Block: true\n")["block"])

    def test_regex_line_with_apostrophe_matches_the_curly_one(self):
        self.assertEqual(self.one("/\\bd'ailleurs/", "Et d\u2019ailleurs."), ["d'ailleurs"])

    def test_regex_line_is_used_as_written(self):
        self.assertEqual(self.hits("/(?i)\\bno\\s+\\w+,\\s*no\\s+\\w+/\n", "No fuss, no muss."), ["No fuss, no muss"])

    def test_regex_line_adds_no_flag(self):
        self.assertEqual(self.hits("/robust/\n", "Robust robust."), ["robust"])

    def test_comment_after_the_first_entry_is_not_a_header(self):
        self.assertEqual(self.hits("foo\n! Match: extra\n! Block: true\n", "foo"), ["foo"])
        family = self.family(self.HEADER + "foo\n! Match: extra\n! Block: true\n")
        self.assertEqual((family["match"], family["block"]), (["a"], False))

    def test_source_lines_leave_the_entries_alone(self):
        sourced = "foo\n! Source: acme, MIT, https://example.org/a.yml\nbar\n"
        self.assertEqual(self.hits(sourced, "foo bar"), self.hits("foo\nbar\n", "foo bar"))
        self.assertEqual(self.hits(sourced, "foo bar"), ["foo", "bar"])

    def test_unknown_key_and_blank_lines_are_skipped(self):
        self.assertEqual(self.hits("! Note: for people\n\nfoo\n", "foo"), ["foo"])

    def test_errors_name_the_line(self):
        cases = {
            "an empty required field": ("! Family:\n", "line 1"),
            "a missing Family": ("! Phrasing: p\n! Match: a\n! Clean: b\n", "Family is missing"),
            "a missing Phrasing": ("! Family: x\n! Match: a\n! Clean: b\n", "Phrasing is missing"),
            "a missing Match": ("! Family: x\n! Phrasing: p\n! Clean: b\n", "Match is missing"),
            "a missing Clean": ("! Family: x\n! Phrasing: p\n! Match: a\n", "Clean is missing"),
            "a Group without its fix": (self.HEADER + "! Group: mine\n", "x.txt: Group phrasing is missing"),
            "a group fix without its Group": (self.HEADER + "! Group phrasing: p\n", "x.txt: Group is missing"),
            "a second Family": (self.HEADER + "! Family: y\n", "line 5: Family appears twice"),
            "a second Block": (self.HEADER + "! Block: true\n! Block: false\n", "line 6: Block appears twice"),
            "a bad Block value": (self.HEADER + "! Block: yes\n", "line 5: Block must be true or false"),
            "a regex that does not compile": (self.HEADER + "foo\n/(/\n", "line 6: the regex does not compile"),
            "a star alone": (self.HEADER + "*\n", "line 5: the pattern matches the empty string"),
            "an empty regex": (self.HEADER + "//\n", "line 5: the pattern matches the empty string"),
            "a regex of nothing": (self.HEADER + "/a*/\n", "line 5: the pattern matches the empty string"),
        }
        for name, (text, message) in cases.items():
            with self.subTest(name):
                with self.assertRaisesRegex(ValueError, message):
                    self.family(text)


class NameTest(unittest.TestCase):
    def load(self, *lists):
        with tempfile.TemporaryDirectory() as tmp:
            pairs = []
            for number, (lang, text) in enumerate(lists):
                path = pathlib.Path(tmp) / f"l{number}.txt"
                path.write_text(text, encoding="utf-8")
                pairs.append((path, lang))
            return markers.load(*pairs)

    def test_a_later_list_of_a_name_and_language_adds_to_the_first(self):
        merged = markers.merge(self.load(("en", "! Family: x\n! Phrasing: First.\n! Match: a\n! Clean: b\nfoo\n"),
                                         ("en", "! Family: x\n! Phrasing: Second.\n! Block: true\n! Match: c\n! Clean: d\nbar\n"),
                                         ("fr", "! Family: x\n! Phrasing: Autre.\n! Match: e\n! Clean: f\nbaz\n")))
        self.assertEqual([(f["lang"], f["phrasing"], f["block"], f["match"]) for f in merged],
                         [("en", "First.", False, ["a", "c"]), ("fr", "Autre.", False, ["e"])])
        self.assertEqual([h["found"] for h in markers.find(*governed.flat("foo bar"), merged, ())], ["foo", "bar"])

    def test_a_name_in_two_languages_reports_a_start_once(self):
        families = self.load(("en", "! Family: x\n! Phrasing: p\n! Match: a\n! Clean: b\n/—/\n"),
                             ("fr", "! Family: x\n! Phrasing: p\n! Match: a\n! Clean: b\n/—/\n"))
        hits = markers.find(*governed.flat("Fast — cheap — done."), families, ())
        for language, kept in ((None, "en"), ("en", "en"), ("fr", "fr")):
            with self.subTest(language=language):
                found = markers.distinct(hits, language)
                self.assertEqual([(h["lang"], h["start"]) for h in found], [(kept, 5), (kept, 13)])


class ExceptionTest(unittest.TestCase):
    HEADER = "! Family: {}\n! Phrasing: Fix it.\n! Match: a\n! Clean: b\n"

    def hits(self, lists, text):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for number, body in enumerate(lists):
                path = pathlib.Path(tmp) / f"l{number}.txt"
                path.write_text(self.HEADER.format(f"f{number}") + body, encoding="utf-8")
                paths.append(path)
            families = markers.load(*((path, "en") for path in paths))
        exceptions = [p for f in families for p in f["exceptions"]]
        return [h["found"] for h in markers.find(*governed.flat(text), families, exceptions)]

    def test_plain_exception_silences_a_hit_inside_its_match(self):
        self.assertEqual(self.hits(["deep dive\n@@deep dive into the heap\n"], "a deep dive into the heap"), [])

    def test_regex_exception_silences_a_hit_inside_its_match(self):
        self.assertEqual(self.hits(["deep dive\n@@/deep dive into the \\w+/\n"], "a deep dive into the heap"), [])

    def test_exception_keeps_its_left_word_edge(self):
        found = self.hits(["deep dive\n@@ deep dive into the heap\n"], "a xdeep dive into the heap")
        self.assertEqual(found, [])
        found = self.hits(["/deep dive/\n@@ deep dive into the heap\n"], "xdeep dive into the heap")
        self.assertEqual(found, ["deep dive"])

    def test_hit_inside_a_quotation_is_left_alone(self):
        self.assertEqual(self.hits(["deep dive\n"], 'Avoid "deep dive" in a reply.'), [])
        self.assertEqual(self.hits(["deep dive\n"], "Avoid a deep dive in a reply."), ["deep dive"])

    def test_exception_in_one_list_silences_the_entry_of_another(self):
        self.assertEqual(self.hits(["deep dive\n", "@@deep dive into the heap\n"], "a deep dive into the heap"), [])

    def test_hit_outside_the_span_stays(self):
        found = self.hits(["deep dive\n@@deep dive into the heap\n"], "a deep dive into the code")
        self.assertEqual(found, ["deep dive"])

    def test_exception_covers_a_hit_from_its_first_visible_character(self):
        found = self.hits([r"/\s+deep dive/" + "\n@@deep dive into the heap\n"], "a deep dive into the heap")
        self.assertEqual(found, [])

    def test_longer_entry_still_hits_after_the_shorter_one_is_silenced(self):
        entries = "deep dive\ndeep dive into the heap and back\n@@deep dive into the heap\n"
        self.assertEqual(self.hits([entries], "a deep dive into the heap and back"), ["deep dive into the heap and back"])

    def test_bad_exception_lines_name_the_line(self):
        for body, message in {"@@/a*/\n": "line 5: the pattern matches the empty string",
                              "@@/(/\n": "line 5: the regex does not compile"}.items():
            with self.subTest(body):
                with self.assertRaisesRegex(ValueError, message):
                    self.hits([body], "text")


class IndexTest(unittest.TestCase):
    TEXTS = [
        "The class serves as a base, and it is a testament to the rich tapestry of the team.",
        "It's not just a tool, it's a game changer. Honestly? Look, the fix means a lot.",
        "Ultimately, the release delivers, highlighting the work. In summary, it shines.",
        "Ce n'est pas qu'un outil, c'est une révolution, une véritable pierre angulaire.",
        "Il ne s'agit pas de vitesse, mais de clarté, témoignant de l'effort. Non seulement rapide, mais sûr.",
    ]

    def test_key_is_the_longest_word_that_touches_no_star(self):
        self.assertEqual(markers.index_key("rich tapestry"), ("tapestry", False))
        self.assertEqual(markers.index_key("*ing analysis"), ("analysis", False))
        self.assertEqual(markers.index_key("unlock*"), ("unlock", True))

    def test_entry_in_a_script_without_spaces_has_no_key(self):
        self.assertIsNone(markers.index_key("日本語"))

    def test_regex_needs_the_literals_that_every_match_has(self):
        self.assertEqual(markers.required_literals(r"(?i)\bnot\s+(?:just|merely)\s+\S+"), {"just", "merely"})
        self.assertEqual(markers.required_literals("(?m)(?:^|(?<=[.!?] ))Actually,"), {"actually,"})
        self.assertIsNone(markers.required_literals(r"(?:a|\w+)"))

    def test_the_filter_keeps_every_hit_of_a_full_compile(self):
        everything = [{**f, "entries": [(None, False, e) for _, _, e in f["entries"]],
                       "patterns": [(p, None) for p, _ in f["patterns"]]} for f in FAMILIES]
        for text in self.TEXTS:
            with self.subTest(text=text):
                self.assertTrue(find(text))
                self.assertEqual(find(text), find(text, everything))


class FindTest(unittest.TestCase):
    def test_select_returns_the_language_and_any(self):
        families = [{"lang": "fr"}, {"lang": "en"}, {"lang": "any"}]
        self.assertEqual(markers.select(families, "fr"), [families[0], families[2]])

    def test_speaks_on_any_and_on_a_list(self):
        self.assertTrue(markers.speaks({"lang": "any"}, "xx"))
        self.assertTrue(markers.speaks({"lang": "fr"}, "fr"))
        self.assertFalse(markers.speaks({"lang": "fr"}, "de"))

    def test_hit_has_the_index_of_its_family(self):
        hits = find("Fast — and the wall stands as a border.")
        self.assertEqual([FAMILIES[h["source"]]["name"] for h in hits], [h["family"] for h in hits])

    def test_select_returns_every_family_with_no_language(self):
        self.assertEqual(markers.select(FAMILIES, None), list(FAMILIES))

    def test_hit_has_its_family_line_and_start(self):
        text = "One.\n\n```\ncode\n```\nThe class serves as a base."
        (hit,) = find(text)
        self.assertEqual((hit["family"], hit["found"], hit["line"]), ("copula-substitute", "serves as", 6))
        self.assertTrue(governed.flat(text)[0][hit["start"]:].startswith("serves as"))

    def test_family_has_every_hit_in_the_order_of_the_text(self):
        hits = find("The wall stands as a border. The class serves as a base.")
        self.assertEqual([h["found"] for h in hits], ["stands as", "serves as"])

    def test_two_patterns_at_one_start_give_one_hit(self):
        family = {"name": "x", "lang": "en", "phrasing": "p", "entries": [], "patterns": [(r"\s*foo   bar\w*", None), (r"foo", None)]}
        (hit,) = markers.find(*governed.flat("One.\n\nfoo   bar" + "x" * 100), [family], ())
        self.assertEqual((hit["found"], hit["line"]), (("foo bar" + "x" * 100)[:80], 3))

    def test_bullet_after_blank_lines_has_its_own_line(self):
        family = {"name": "x", "lang": "en", "phrasing": "p", "entries": [], "patterns": [(r"(?m)^\s*- \*\*Label", None)]}
        (hit,) = markers.find(*governed.flat("Intro.\n\n\n- **Label:** text"), [family], ())
        self.assertEqual((hit["found"], hit["line"]), ("- **Label", 4))

    def test_final_contrast_before_a_run_of_quote_lines(self):
        hits = find("The script runs, no guessing\n> Build log\n> Exit 0")
        self.assertEqual([h["family"] for h in hits], ["negative-parallelism"])

    def test_first_keeps_the_first_hit_of_each_family(self):
        hits = markers.first(find("Fast — and the wall stands as a border. The class serves as a base — yes."))
        self.assertEqual([(h["family"], h["lang"], h["found"]) for h in hits],
                         [("copula-substitute", "en", "stands as"), ("em-dash", "en", "—"), ("em-dash", "fr", "—")])

    def test_label_names_the_family_and_its_language(self):
        (hit,) = find("The class serves as a base.")
        self.assertEqual(markers.label(hit), "copula-substitute [en]")

    def test_english_families_hit_a_french_reply(self):
        reply = "Le fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte."
        language, _, hits = markers.scan(reply, SETTINGS)
        self.assertEqual((language, [(h["family"], h["found"]) for h in hits]), ("fr", [("banned-vocab", "robust")]))

    def test_short_reply_runs_every_family(self):
        language, _, hits = markers.scan("Pushed — CI is green. The class serves as a base.", SETTINGS)
        self.assertIsNone(language)
        self.assertEqual([(h["family"], h["lang"]) for h in hits], [("copula-substitute", "en"), ("em-dash", "en"), ("em-dash", "fr")])

    def test_scan_runs_every_family_on_a_text_with_no_language(self):
        language, _, hits = markers.scan("Le fichier est robust. The class serves as a base.", SETTINGS)
        self.assertIsNone(language)
        self.assertEqual([h["family"] for h in hits], ["banned-vocab", "copula-substitute"])

    def test_scan_runs_the_english_families_on_a_french_text(self):
        reply = "Le fichier est robust, et la commande le lit dans le dossier de la session qui est ouverte."
        language, _, hits = markers.scan(reply, SETTINGS)
        self.assertEqual((language, [h["family"] for h in hits]), ("fr", ["banned-vocab"]))

    def test_scan_returns_every_hit_of_a_family(self):
        text = "The hook reads the reply from the host, and it stores the hits for the next prompt of the session.\n"
        _, _, hits = markers.scan(text + "The wall stands as a border.\n\nThe class serves as a base.\n", SETTINGS)
        self.assertEqual([(h["found"], h["line"]) for h in hits], [("stands as", 2), ("serves as", 4)])


class DetectTest(unittest.TestCase):
    ENGLISH = "The hook reads the reply from the host, and it stores the hits for the next prompt of the session."
    FRENCH = "Le hook lit la réponse de l'hôte, et il garde les erreurs pour la prochaine demande de la session, dans le dossier."
    SENTENCES = {
        "zh": "这是一个关于系统如何读取文件并保存结果的很好的例子。",
        "ja": "このシステムは、ファイルを読み込んで結果を保存することができます。",
        "th": "ระบบนี้อ่านไฟล์และบันทึกผลลัพธ์ได้อย่างรวดเร็วและปลอดภัย",
        "hi": "यह प्रणाली फ़ाइल को पढ़ती है और परिणाम को सहेजती है और यह बहुत तेज़ है।",
        "de": "Das System liest die Datei und speichert das Ergebnis, weil es für die Nutzer wichtig ist.",
        "ru": "Система читает файл и сохраняет результат, потому что это важно для всех пользователей.",
    }
    INLINE = "An inline comment is a comment on the same line as a statement."

    def detect(self, text):
        return markers.detect(governed.flat(text)[0], markers.stopwords(*markers.STOPWORDS))

    def test_english(self):
        self.assertEqual(self.detect(self.ENGLISH), ("en", "en"))

    def test_french(self):
        self.assertEqual(self.detect(self.FRENCH), ("fr", "fr"))

    def test_one_sentence_of_each_script_is_detected(self):
        for lang, text in self.SENTENCES.items():
            with self.subTest(lang):
                self.assertEqual(self.detect(text), (lang, lang))

    def test_four_words_have_no_language(self):
        self.assertEqual(self.detect("Lies die Datei jetzt.")[0], None)

    def test_a_close_score_has_a_top_and_no_language(self):
        self.assertEqual(self.detect(self.INLINE), (None, "en"))

    def test_code_does_not_count(self):
        self.assertEqual(self.detect("```\n" + self.ENGLISH + "\n```\nLe fichier est là."), (None, "fr"))

    def test_a_tie_has_no_top(self):
        both = {"scripts": frozenset({"LATIN"}), "words": {"x": 1.0}}
        self.assertEqual(markers.detect("x", {"aa": both, "bb": both}), (None, None))

    def test_a_sole_candidate_ranks_against_zero(self):
        self.assertEqual(self.detect("Καλή τύχη."), (None, None))

    def test_no_letter_has_no_language(self):
        self.assertEqual(self.detect("12345 !?"), (None, None))

    def test_kana_makes_a_text_japanese_whatever_the_other_words(self):
        self.assertEqual(self.detect("カー Microsoft Adobe Excel"), ("ja", "ja"))

    def test_the_iteration_mark_is_a_cjk_letter_of_zh_and_ja(self):
        stopwords = markers.stopwords(*markers.STOPWORDS)
        self.assertEqual(markers.script("々"), "CJK")
        self.assertEqual(markers.script("ー"), "KATAKANA")
        self.assertEqual([lang for lang, e in stopwords.items() if "CJK" in e["scripts"]], ["ja", "zh"])
        self.assertEqual(self.detect("々々々"), (None, None))

    def test_the_corpus_has_no_wrong_language(self):
        stopwords = markers.stopwords(*markers.STOPWORDS)
        result = {"right": 0, "None": 0, "wrong": 0}
        corpus = ROOT / "evals" / "corpus"
        pinned = [*corpus.glob("en-pep-*.txt"), *(corpus / f"fr-{name}.txt" for name in (
            "algorithme", "base-de-donnees", "cryptographie", "linux", "systeme-d-exploitation"))]
        for path in sorted(pinned):
            flat = governed.flat(path.read_text(encoding="utf-8"))[0]
            for paragraph in re.split(r"\n\s*\n", flat):
                if len(paragraph.split()) > 15:
                    language = markers.detect(paragraph, stopwords)[0]
                    result["right" if language == path.name[:2] else "None" if language is None else "wrong"] += 1
        self.assertEqual(result["wrong"], 0, result)
        self.assertEqual(sum(result.values()), 1480)
        self.assertGreaterEqual(result["right"], 1450)


class StopwordFileTest(unittest.TestCase):
    def read(self, text):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = pathlib.Path(tmp.name, "xx.txt")
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_or_empty_or_repeated_header_is_an_error(self):
        for text, problem in (
            ("! Script: LATIN\nword\n", "Lang is missing"),
            ("! Lang: xx\nword\n", "Script is missing"),
            ("! Lang: xx\nword\n! Script: LATIN\n", "line 2: Script is missing"),
            ("! Lang:\n! Script: LATIN\n", "line 1: Lang is empty"),
            ("! Lang: xx\n! Lang: yy\n! Script: LATIN\n", "line 2: Lang appears twice"),
        ):
            with self.subTest(text):
                path = self.read(text)
                with self.assertRaisesRegex(ValueError, f"{re.escape(str(path))}.*{problem}"):
                    markers.read_stopwords(path)

    def test_a_word_after_the_header_may_start_with_a_bang(self):
        data = markers.read_stopwords(self.read("! Lang: xx\n! Script: LATIN, CYRILLIC\n!\n!a\nB\n"))
        self.assertEqual(data, {"lang": "xx", "scripts": frozenset({"LATIN", "CYRILLIC"}), "words": ["!", "!a", "b"]})

    def test_a_word_in_two_languages_weighs_half(self):
        one, two = self.read("! Lang: xx\n! Script: LATIN\nsame\nonly\n"), self.read("! Lang: yy\n! Script: LATIN\nsame\n")
        data = markers.stopwords(one, two)
        self.assertEqual(data["xx"]["words"], {"same": 0.5, "only": 1.0})
        self.assertEqual(data["yy"]["words"], {"same": 0.5})

    def test_two_files_of_a_language_count_a_word_once(self):
        one, two = self.read("! Lang: xx\n! Script: LATIN\nsame\n"), self.read("! Lang: xx\n! Script: CYRILLIC\nsame\n")
        self.assertEqual(markers.stopwords(one, two), {"xx": {"scripts": frozenset({"LATIN", "CYRILLIC"}), "words": {"same": 1.0}}})

    def test_each_shipped_file_has_both_headers(self):
        self.assertEqual(len(markers.STOPWORDS), 58)
        for path in markers.STOPWORDS:
            with self.subTest(path.name):
                data = markers.read_stopwords(path)
                self.assertEqual(data["lang"], path.stem)
                self.assertTrue(data["scripts"] and data["words"])


if __name__ == "__main__":
    unittest.main()
