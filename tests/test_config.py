import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import config  # noqa: E402
from test_hosts import no_download  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
COPULA = "The class serves as a base for the parser, and the tests of the module use it for the checks."
DASH = "The class is a base for the parser — and the tests of the module use it for the checks."
FRENCH = "Il s'avère que le fichier de configuration est dans le dossier, et que la commande ne le lit pas."
FRENCH_COPULA = "Le fichier de configuration est dans le dossier, et la commande ne le lit pas, car la classe serves as une base."
GERMAN = "Die Klasse ist die Basis für den Parser, und die Tests des Moduls nutzen sie für die Prüfung der Daten und der Regeln."



class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = pathlib.Path(tmp.name)
        self.user = self.root / "config" / "skinsuit"
        self.user.mkdir(parents=True)
        self.project = self.root / "project"
        self.cwd = self.project / "src" / "lib"
        self.cwd.mkdir(parents=True)
        self.env = {**os.environ, "XDG_STATE_HOME": str(self.root / "state"), "XDG_CONFIG_HOME": str(self.root / "config"),
                    "XDG_DATA_HOME": no_download(self.root)}

    def write(self, path, data):
        path.write_text(json.dumps(data) if isinstance(data, dict) else data, encoding="utf-8")

    def hook(self, event, **payload):
        payload = {"session_id": "s1", "cwd": str(self.cwd), **payload}
        result = subprocess.run([sys.executable, str(HOOK), "claude", event], input=json.dumps(payload), capture_output=True, text=True, env=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout) if result.stdout else None

    def reminder(self, reply, **flags):
        out = self.hook("reply", last_assistant_message=reply, **flags)
        self.assertIsNone(out)
        out = self.hook("prompt", prompt="next")
        return out["hookSpecificOutput"]["additionalContext"] if out else ""

    def test_each_level_overrides_the_one_before(self):
        self.assertIn("copula-substitute", self.reminder(COPULA))
        self.write(self.user / "config.json", {"families": {"copula-substitute": "off"}})
        self.assertEqual(self.reminder(COPULA), "")
        self.write(self.project / ".skinsuit.json", {"families": {"copula-substitute": "remind"}})
        self.assertIn("copula-substitute", self.reminder(COPULA))

    def test_nearest_project_file_wins(self):
        self.write(self.project / ".skinsuit.json", {"families": {"copula-substitute": "off"}})
        self.write(self.project / "src" / ".skinsuit.json", {})
        self.assertIn("copula-substitute", self.reminder(COPULA))

    def test_unknown_key_is_reported_and_the_hook_exits_0(self):
        self.write(self.project / ".skinsuit.json", {"gates": "block"})
        out = self.hook("prompt", prompt="next")
        self.assertIn("unknown key 'gates'", out["systemMessage"])
        self.assertIn(".skinsuit.json", out["systemMessage"])
        log = (self.root / "state" / "skinsuit" / "hook.log").read_text(encoding="utf-8").splitlines()
        self.assertIn("unknown key 'gates'", json.loads(log[-1])["error"])

    def test_bad_values_are_reported(self):
        for data, message in (({"gate": "stop"}, "gate 'stop'"), ({"families": {"em-dash": "never"}}, "action 'never'"),
                              ({"families": {"nope": "off"}}, "unknown family 'nope'"), ({"bans": "x.json"}, "bans must be a JSON list"),
                              ({"bans": ["missing.json"]}, "bans file missing.json"), ("[1]", "JSON object"),
                              ({"bans": [1]}, "bans must be a list of file names"),
                              ({"digest": "../../config/skinsuit/config.json"}, "outside the folder"),
                              ({"bans": ["/etc/passwd"]}, "outside the folder"),
                              ({"digest": "/etc/passwd"}, "outside the folder"),
                              ({"bans": ["../config/skinsuit/config.json"]}, "outside the folder")):
            with self.subTest(data):
                self.write(self.project / ".skinsuit.json", data)
                self.assertIn(message, self.hook("prompt", prompt="next")["systemMessage"])

    def test_symlink_out_of_the_project_is_refused(self):
        secret = self.root / "secret.md"
        self.write(secret, "token")
        (self.project / "rules.md").symlink_to(secret)
        self.write(self.project / ".skinsuit.json", {"digest": "rules.md"})
        self.assertIn("outside the folder", self.hook("prompt", prompt="next")["systemMessage"])
        self.assertNotIn("token", json.dumps(self.hook("session-start")))

    def test_block_once_then_remind(self):
        self.write(self.user / "config.json", {"gate": "block"})
        out = self.hook("reply", last_assistant_message=COPULA)
        self.assertEqual(out["decision"], "block")
        self.assertIn("copula-substitute", out["reason"])
        self.assertIn("copula-substitute", self.reminder(COPULA, stop_hook_active=True))

    def test_reply_with_no_language_only_reminds(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("copula-substitute", self.reminder("The class serves as a base."))

    def hook_log(self):
        return [json.loads(line) for line in (self.root / "state" / "skinsuit" / "hook.log").read_text().splitlines()]

    def test_french_reply_with_an_english_hit_only_reminds(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("copula-substitute", self.reminder(FRENCH_COPULA))
        self.assertEqual(self.hook_log()[0]["lang"], "fr")

    def test_english_reply_with_the_same_hit_blocks(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertEqual(self.hook("reply", last_assistant_message=COPULA)["decision"], "block")

    def test_mixed_reply_reminds_the_families_of_both_languages(self):
        context = self.reminder(COPULA + "\n\n" + FRENCH)
        self.assertIn("copula-substitute", context)
        self.assertIn("dramatic-reveal-fr", context)

    def test_user_list_for_two_languages_blocks_in_both(self):
        self.write(self.project / "mine.txt", "! Family: shiny-xx\n! Lang: en, fr\n! Phrasing: Name the thing.\n! Block: true\n"
                   "! Match: A shiny tool.\n! Clean: A tool.\nshiny\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.txt"]})
        self.write(self.user / "config.json", {"gate": "block"})
        for reply in ("The shiny class is a base for the parser, and the tests of the module use it for the checks.",
                      "Le shiny fichier de configuration est dans le dossier, et la commande ne le lit pas dans la session."):
            with self.subTest(reply):
                self.assertEqual(self.hook("reply", last_assistant_message=reply)["decision"], "block")

    def test_two_lists_with_one_name_decide_by_their_own_language(self):
        self.write(self.project / "mine.txt", "! Family: copula-substitute\n! Lang: fr\n! Phrasing: Dis la chose.\n! Block: true\n"
                   "! Match: Le socle fait office de base.\n! Clean: Le socle est une base.\nfait office de\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.txt"]})
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("copula-substitute", self.reminder(FRENCH_COPULA))
        french = "Le fichier de configuration est dans le dossier, et la commande ne le lit pas, car la classe fait office de base."
        self.assertEqual(self.hook("reply", last_assistant_message=french)["decision"], "block")

    def test_family_without_block_only_reminds(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("em-dash", self.reminder(DASH))

    def test_block_needs_block_true_in_the_ban_list(self):
        self.write(self.user / "config.json", {"families": {"em-dash": "block"}})
        self.assertIn("cannot block", self.hook("prompt", prompt="next")["systemMessage"])

    def test_remind_action_stops_a_block(self):
        self.write(self.user / "config.json", {"gate": "block", "families": {"copula-substitute": "remind"}})
        self.assertIn("copula-substitute", self.reminder(COPULA))

    def test_extra_language_family_and_digest(self):
        self.write(self.project / "de.txt", "! Family: basis-de\n! Lang: de\n! Phrasing: Nenne die Sache.\n"
                   "! Match: Die Basis ist klar.\n! Clean: Die Grundlage ist klar.\nBasis\n")
        (self.project / "rules.md").write_text("Write every date in ISO format.\n", encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"bans": ["de.txt"], "digest": "rules.md"})
        self.assertIn("basis-de", self.reminder(GERMAN))
        context = self.hook("session-start", source="startup")["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(context.startswith("Write every date in ISO format.\n"))
        self.assertTrue(context.rstrip().endswith('until the user sends "skinsuit".'))

    def test_bad_user_family_names_its_file(self):
        self.write(self.project / "mine.txt", "! Family: x\n! Match: a\n! Clean: b\nx\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.txt"]})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("mine.txt", message)
        self.assertIn("Lang is missing", message)

    def test_user_ban_list_adds_a_hit(self):
        self.write(self.project / "mine.txt", "! Family: shiny-xx\n! Lang: any\n! Phrasing: Name the thing.\n"
                   "! Match: A shiny tool.\n! Clean: A tool.\nshiny\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.txt"]})
        self.assertIn("shiny-xx", self.reminder("The shiny class is a base for the parser of the tests."))

    def exception_list(self, header="! Lang: any\n", **families):
        self.write(self.project / "mine.txt", "! Family: only-exceptions\n" + header + "! Phrasing: p\n"
                   "! Match: a\n! Clean: b\n@@deep dive into the heap\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.txt"], **families})

    def test_user_exception_silences_a_shipped_entry(self):
        self.exception_list()
        self.assertEqual(self.reminder("A deep dive into the heap shows the leak in the cache of the parser of the tests."), "")
        reply = "A deep dive into the code shows the leak in the cache of the parser of the tests."
        self.assertEqual(self.reminder(reply).count("banned-vocab"), 1)

    def test_exception_applies_when_its_list_is_off(self):
        self.exception_list(families={"only-exceptions": "off"})
        self.assertEqual(self.reminder("A deep dive into the heap shows the leak in the cache of the parser of the tests."), "")

    def test_exception_applies_on_a_reply_of_another_language(self):
        self.exception_list(header="! Lang: fr\n")
        reply = "The class is a base for the parser, and a deep dive into the heap shows the leak in the cache of the tests."
        self.assertEqual(self.reminder(reply), "")

    def test_user_stopword_file_adds_a_word_to_its_language(self):
        reply = "Zork zork zork zork zork zork zork."
        self.write(self.project / ".skinsuit.json", {"bans": ["words.txt"]})
        self.write(self.project / "words.txt", "! Lang: en\n! Script: LATIN\nzork\n")
        self.hook("reply", last_assistant_message=reply)
        self.assertEqual(self.hook_log()[-1]["lang"], "en")
        (self.project / ".skinsuit.json").unlink()
        self.hook("reply", last_assistant_message=reply)
        self.assertIsNone(self.hook_log()[-1]["lang"])

    def test_user_stopword_file_without_lang_names_the_file(self):
        self.write(self.project / "words.txt", "! Script: LATIN\nzork\n")
        self.write(self.project / ".skinsuit.json", {"bans": ["words.txt"]})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("words.txt", message)
        self.assertIn("Lang is missing", message)

    def test_json_file_in_bans_gives_a_message_that_names_it(self):
        self.write(self.project / "old.json", {"lang": "xx", "stopwords": [], "families": []})
        self.write(self.project / ".skinsuit.json", {"bans": ["old.json"]})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("old.json", message)
        self.assertIn("Family is missing", message)

    def test_long_digest_file_is_refused(self):
        (self.project / "rules.md").write_text("x" * 9000, encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"digest": "rules.md"})
        self.assertIn("over 10000", self.hook("session-start", source="startup")["systemMessage"])



class ParserFamiliesTest(unittest.TestCase):
    """The parser families in the settings: remind or off, never block, names reserved."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir / "config")})
        patch.start()
        self.addCleanup(patch.stop)

    def load(self, data, bans=None):
        if bans is not None:
            (self.dir / "mine.txt").write_text(bans)
        (self.dir / ".skinsuit.json").write_text(json.dumps(data))
        return config.load(str(self.dir))

    def test_all_parser_families_are_on_by_default(self):
        self.assertEqual(self.load({})["parser"], list(config.parser_families.FAMILIES))

    def test_off_drops_a_parser_family(self):
        self.assertNotIn("noun-stack", self.load({"families": {"noun-stack": "off"}})["parser"])

    def test_block_on_a_parser_family_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "cannot block"):
            self.load({"families": {"noun-stack": "block"}})

    def test_ban_file_cannot_reuse_a_parser_name(self):
        family = "! Family: noun-stack\n! Lang: en\n! Phrasing: p\n! Match: a\n! Clean: b\nx\n"
        with self.assertRaisesRegex(ValueError, "belongs to a parser family"):
            self.load({"bans": ["mine.txt"]}, bans=family)

if __name__ == "__main__":
    unittest.main()
