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
        for data, message in (({"gate": "stop"}, "gate 'stop'"), ({"files": "maybe"}, ".skinsuit.json: files 'maybe'"),
                              ({"families": {"em-dash": "never"}}, "action 'never'"),
                              ({"families": {"nope": "off"}}, "unknown family or group 'nope'"), ({"markers": ["x.json"]}, "markers must be a JSON dict"),
                              ({"markers": {"en": ["missing.json"]}}, "markers 'en' file missing.json"), ("[1]", "JSON object"),
                              ({"markers": {"en": [1]}}, "markers 'en' must be a list of file names"),
                              ({"markers": {"en": "x.txt"}}, "markers 'en' must be a list of file names"),
                              ({"bans": ["x.txt"]}, 'use "markers", keyed by language'),
                              ({"families": {"em-dash-fr": "off"}}, "use 'em-dash'"),
                              ({"digest": "../../config/skinsuit/config.json"}, "outside the folder"),
                              ({"markers": {"en": ["/etc/passwd"]}}, "outside the folder"),
                              ({"digest": "/etc/passwd"}, "outside the folder"),
                              ({"markers": {"en": ["../config/skinsuit/config.json"]}}, "outside the folder")):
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
        self.assertIn("copula-substitute [en]", out["reason"])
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
        self.assertIn("dramatic-reveal [fr]", context)

    def test_user_list_for_two_languages_blocks_in_both(self):
        self.write(self.project / "mine.txt", "! Family: shiny-xx\n! Phrasing: Name the thing.\n! Block: true\n"
                   "! Match: A shiny tool.\n! Clean: A tool.\nshiny\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["mine.txt"], "fr": ["mine.txt"]}})
        self.write(self.user / "config.json", {"gate": "block"})
        for reply in ("The shiny class is a base for the parser, and the tests of the module use it for the checks.",
                      "Le shiny fichier de configuration est dans le dossier, et la commande ne le lit pas dans la session."):
            with self.subTest(reply):
                self.assertEqual(self.hook("reply", last_assistant_message=reply)["decision"], "block")
                # A session blocks once until the next prompt.
                self.hook("prompt", prompt="next")

    def test_two_lists_with_one_name_decide_by_their_own_language(self):
        self.write(self.project / "mine.txt", "! Family: copula-substitute\n! Phrasing: Dis la chose.\n! Block: true\n"
                   "! Match: Le socle zorglub de base.\n! Clean: Le socle est une base.\nzorglub de\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"fr": ["mine.txt"]}})
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("copula-substitute", self.reminder(FRENCH_COPULA))
        french = "Le fichier de configuration est dans le dossier, et la commande ne le lit pas, car la classe zorglub de base."
        self.assertEqual(self.hook("reply", last_assistant_message=french)["decision"], "block")

    def test_family_without_block_only_reminds(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("em-dash", self.reminder(DASH))

    def test_block_needs_block_true_in_the_marker_list(self):
        self.write(self.user / "config.json", {"families": {"em-dash": "block"}})
        self.assertIn("cannot block", self.hook("prompt", prompt="next")["systemMessage"])

    def test_remind_action_stops_a_block(self):
        self.write(self.user / "config.json", {"gate": "block", "families": {"copula-substitute": "remind"}})
        self.assertIn("copula-substitute", self.reminder(COPULA))

    def test_extra_language_family_and_digest(self):
        self.write(self.project / "de.txt", "! Family: basis-de\n! Phrasing: Nenne die Sache.\n"
                   "! Match: Die Basis ist klar.\n! Clean: Die Grundlage ist klar.\nBasis\n")
        (self.project / "rules.md").write_text("Write every date in ISO format.\n", encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"markers": {"de": ["de.txt"]}, "digest": "rules.md"})
        self.assertIn("basis-de", self.reminder(GERMAN))
        context = self.hook("session-start", source="startup")["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(context.startswith("Write every date in ISO format.\n"))
        self.assertTrue(context.rstrip().endswith('until the user sends "skinsuit".'))

    def test_bad_user_family_names_its_file(self):
        self.write(self.project / "mine.txt", "! Family: x\n! Match: a\n! Clean: b\nx\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["mine.txt"]}})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("mine.txt", message)
        self.assertIn("'en'", message)
        self.assertIn("Phrasing is missing", message)

    def test_user_marker_list_adds_a_hit(self):
        self.write(self.project / "mine.txt", "! Family: shiny-xx\n! Phrasing: Name the thing.\n"
                   "! Match: A shiny tool.\n! Clean: A tool.\nshiny\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"any": ["mine.txt"]}})
        self.assertIn("shiny-xx", self.reminder("The shiny class is a base for the parser of the tests."))

    def test_user_list_with_a_shipped_name_adds_to_that_family(self):
        self.write(self.project / "mine.txt", "! Family: banned-vocab\n! Phrasing: Mine.\n"
                   "! Match: A shiny tool.\n! Clean: A tool.\nshiny\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["mine.txt"]}})
        reminder = self.reminder("The shiny class is a base for the parser of the tests.")
        self.assertEqual(reminder.count("banned-vocab"), 1)
        self.assertNotIn("Mine.", reminder)

    def exception_list(self, lang="any", **families):
        self.write(self.project / "mine.txt", "! Family: only-exceptions\n! Phrasing: p\n"
                   "! Match: a\n! Clean: b\n@@deep dive into the heap\n")
        self.write(self.project / ".skinsuit.json", {"markers": {lang: ["mine.txt"]}, **families})

    def test_user_exception_silences_a_shipped_entry(self):
        self.exception_list()
        self.assertEqual(self.reminder("A deep dive into the heap shows the leak in the cache of the parser of the tests."), "")
        reply = "A deep dive into the code shows the leak in the cache of the parser of the tests."
        self.assertEqual(self.reminder(reply).count("banned-vocab"), 1)

    def test_exception_applies_when_its_list_is_off(self):
        self.exception_list(families={"only-exceptions": "off"})
        self.assertEqual(self.reminder("A deep dive into the heap shows the leak in the cache of the parser of the tests."), "")

    def test_exception_applies_on_a_reply_of_another_language(self):
        self.exception_list("fr")
        reply = "The class is a base for the parser, and a deep dive into the heap shows the leak in the cache of the tests."
        self.assertEqual(self.reminder(reply), "")

    def test_user_stopword_file_adds_a_word_to_its_language(self):
        reply = "Zork zork zork zork zork zork zork."
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["words.txt"]}})
        self.write(self.project / "words.txt", "! Lang: en\n! Script: LATIN\nzork\n")
        self.hook("reply", last_assistant_message=reply)
        self.assertEqual(self.hook_log()[-1]["lang"], "en")
        (self.project / ".skinsuit.json").unlink()
        self.hook("reply", last_assistant_message=reply)
        self.assertIsNone(self.hook_log()[-1]["lang"])

    def test_user_stopword_file_without_lang_names_the_file(self):
        self.write(self.project / "words.txt", "! Script: LATIN\nzork\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["words.txt"]}})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("words.txt", message)
        self.assertIn("Lang is missing", message)

    def test_stopword_file_under_another_language_names_both(self):
        self.write(self.project / "words.txt", "! Lang: en\n! Script: LATIN\nzork\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"fr": ["words.txt"]}})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("words.txt", message)
        self.assertIn("'en'", message)
        self.assertIn("'fr'", message)

    def test_stopword_file_under_any_is_refused(self):
        self.write(self.project / "words.txt", "! Lang: any\n! Script: LATIN\nzork\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"any": ["words.txt"]}})
        self.assertIn("'any'", self.hook("prompt", prompt="next")["systemMessage"])

    def test_a_key_that_is_no_language_is_refused(self):
        self.write(self.project / "mine.txt", "! Family: mine\n! Phrasing: Cut it.\n! Block: true\n! Match: A zorglub.\n! Clean: A cat.\nzorglub\n")
        self.write(self.project / ".skinsuit.json", {"markers": {"EN": ["mine.txt"]}})
        self.assertIn("'EN' is not `any` nor a language", self.hook("prompt", prompt="next")["systemMessage"])

    def test_json_file_in_markers_gives_a_message_that_names_it(self):
        self.write(self.project / "old.json", {"lang": "xx", "stopwords": [], "families": []})
        self.write(self.project / ".skinsuit.json", {"markers": {"en": ["old.json"]}})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("old.json", message)
        self.assertIn("Family is missing", message)

    def test_long_digest_file_is_refused(self):
        (self.project / "rules.md").write_text("x" * 9000, encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"digest": "rules.md"})
        self.assertIn("over 10000", self.hook("session-start", source="startup")["systemMessage"])



class LoadCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        patch = mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.dir / "config")})
        patch.start()
        self.addCleanup(patch.stop)

    def load(self, data, marker_list=None):
        if marker_list is not None:
            (self.dir / "mine.txt").write_text(marker_list)
        (self.dir / ".skinsuit.json").write_text(json.dumps(data))
        return config.load(str(self.dir))


class FilesSettingTest(LoadCase):
    """The `files` key, and the command that saves it in the user file."""

    SKINSUIT = ROOT / "skills" / "skinsuit" / "scripts" / "skinsuit.py"

    def settings(self, *args, cwd=None):
        return subprocess.run([sys.executable, str(self.SKINSUIT), "settings", *args], capture_output=True, text=True,
                              env={**os.environ, "XDG_CONFIG_HOME": str(self.dir / "config")}, cwd=cwd or self.dir)

    def user(self):
        return self.dir / "config" / "skinsuit" / "config.json"

    def test_files_is_ask_by_default_and_a_project_file_overrides_the_user_file(self):
        self.assertEqual(config.load(str(self.dir))["files"], "ask")
        self.user().parent.mkdir(parents=True)
        self.user().write_text('{"files": "fix"}')
        self.assertEqual(config.load(str(self.dir))["files"], "fix")
        self.assertEqual(self.load({"files": "remind"})["files"], "remind")

    def test_the_command_saves_the_value_and_keeps_the_other_keys(self):
        self.user().parent.mkdir(parents=True)
        self.user().write_text('{"gate": "block", "families": {"em-dash": "off"}}')
        result = self.settings("files", "fix")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(str(self.user()), result.stdout)
        self.assertEqual(json.loads(self.user().read_text()), {"gate": "block", "families": {"em-dash": "off"}, "files": "fix"})
        self.assertEqual(sorted(p.name for p in self.user().parent.iterdir()), ["config.json"])
        self.assertFalse((self.dir / ".skinsuit.json").exists())

    def test_the_command_creates_the_user_file(self):
        self.assertEqual(self.settings("files", "remind").returncode, 0)
        self.assertEqual(json.loads(self.user().read_text()), {"files": "remind"})

    def test_a_bad_value_or_a_broken_user_file_is_left_alone(self):
        result = self.settings("files", "maybe")
        self.assertEqual(result.returncode, 1)
        self.assertIn("files 'maybe'", result.stderr)
        self.assertFalse(self.user().exists())
        self.user().parent.mkdir(parents=True)
        self.user().write_text('{"gate": ')
        result = self.settings("files", "fix")
        self.assertEqual(result.returncode, 1)
        self.assertIn("not valid JSON, so it stays as it is", result.stderr)
        self.assertEqual(self.user().read_text(), '{"gate": ')

    def test_the_command_names_a_project_file_that_overrides_it(self):
        (self.dir / ".skinsuit.json").write_text('{"files": "ask"}')
        result = self.settings("files", "remind")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("a .skinsuit.json of this project sets files to 'ask'", result.stdout)

    def test_other_arguments_print_the_usage(self):
        for args in ((), ("files",), ("gate", "block"), ("files", "fix", "now")):
            with self.subTest(args):
                result = self.settings(*args)
                self.assertEqual(result.returncode, 2)
                self.assertIn("settings files ask|fix|remind", result.stderr)

    @unittest.skipIf(os.name == "nt", "a symlink needs a privilege on Windows")
    def test_the_command_writes_through_a_symlink(self):
        dotfiles = self.dir / "dotfiles" / "config.json"
        dotfiles.parent.mkdir()
        dotfiles.write_text('{"gate": "block"}')
        self.user().parent.mkdir(parents=True)
        self.user().symlink_to(dotfiles)
        self.assertEqual(self.settings("files", "fix").returncode, 0)
        self.assertTrue(self.user().is_symlink())
        self.assertEqual(json.loads(dotfiles.read_text()), {"gate": "block", "files": "fix"})


class ParserFamiliesTest(LoadCase):
    """The parser families in the settings: remind or off, never block, names reserved."""

    def test_all_parser_families_are_on_by_default(self):
        self.assertEqual(self.load({})["parser"], list(config.parser_families.FAMILIES))

    def test_off_drops_a_parser_family(self):
        self.assertNotIn("noun-stack", self.load({"families": {"noun-stack": "off"}})["parser"])

    def test_block_on_a_parser_family_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "cannot block"):
            self.load({"families": {"noun-stack": "block"}})

    def test_marker_list_cannot_reuse_a_parser_name(self):
        family = "! Family: noun-stack\n! Phrasing: p\n! Match: a\n! Clean: b\nx\n"
        with self.assertRaisesRegex(ValueError, "belongs to a parser family"):
            self.load({"markers": {"en": ["mine.txt"]}}, marker_list=family)


class ReplyOnlyTest(LoadCase):
    """reply-only: a family is off for the lines that a turn adds to files, and keeps its default action for replies."""

    def names(self, settings, key):
        return {(f["name"], f["lang"], f["action"]) for f in settings[key]}

    def test_a_marker_family_keeps_its_default_action_for_replies(self):
        settings = self.load({"families": {"em-dash": "reply-only"}})
        self.assertIn(("em-dash", "en", "remind"), self.names(settings, "families"))
        self.assertNotIn("em-dash", {name for name, _, _ in self.names(settings, "file_families")})
        self.assertIn(("x-means-y", "fr", "block"), self.names(settings, "file_families"))

    def test_a_parser_family_stays_on_for_replies(self):
        settings = self.load({"families": {"noun-stack": "reply-only"}})
        self.assertIn("noun-stack", settings["parser"])
        self.assertNotIn("noun-stack", settings["file_parser"])

    def test_a_project_file_overrides_the_user_file(self):
        user = self.dir / "config" / "skinsuit" / "config.json"
        user.parent.mkdir(parents=True)
        user.write_text(json.dumps({"families": {"em-dash": "reply-only", "noun-stack": "reply-only"}}))
        settings = self.load({"families": {"em-dash": "remind", "noun-stack": "remind"}})
        self.assertIn("em-dash", {name for name, _, _ in self.names(settings, "file_families")})
        self.assertIn("noun-stack", settings["file_parser"])

    def test_an_unknown_family_names_its_file(self):
        with self.assertRaisesRegex(ValueError, r"\.skinsuit\.json: unknown family or group 'nope'"):
            self.load({"families": {"nope": "reply-only"}})


class FamilyNamesTest(LoadCase):
    """A family setting names a family without its language and covers every language of that name."""

    def actions(self, data):
        return {(f["name"], f["lang"]): f["action"] for f in self.load(data)["families"]}

    def test_off_covers_every_language_of_the_name(self):
        names = {name for name, _ in self.actions({"families": {"em-dash": "off"}})}
        self.assertNotIn("em-dash", names)
        self.assertIn("x-means-y", names)

    def test_a_list_without_an_override_keeps_its_own_flag(self):
        actions = self.actions({})
        self.assertEqual((actions["x-means-y", "en"], actions["x-means-y", "fr"]), ("remind", "block"))

    def test_block_needs_every_list_of_the_name_to_allow_it(self):
        with self.assertRaisesRegex(ValueError, "cannot block.*'en'"):
            self.load({"families": {"x-means-y": "block"}})

    def test_remind_covers_every_language_of_the_name(self):
        actions = self.actions({"families": {"x-means-y": "remind"}})
        self.assertEqual((actions["x-means-y", "en"], actions["x-means-y", "fr"]), ("remind", "remind"))

    def test_a_name_with_a_language_suffix_gives_the_bare_name(self):
        with self.assertRaisesRegex(ValueError, "use 'x-means-y'"):
            self.load({"families": {"x-means-y-fr": "off"}})

    def test_a_config_with_bans_says_to_use_markers(self):
        with self.assertRaisesRegex(ValueError, 'unknown key .bans.: use "markers", keyed by language'):
            self.load({"bans": ["mine.txt"]})

    def test_one_stopword_file_goes_under_its_own_language(self):
        (self.dir / "words.txt").write_text("! Lang: xx\n! Script: LATIN\nzork\n")
        self.assertIn(self.dir / "words.txt", self.load({"markers": {"xx": ["words.txt"]}})["stopwords"])


class GroupsTest(LoadCase):
    """A group id in `families` sets the action of the families of that group."""

    LIST = "! Family: {name}\n! Phrasing: p\n{group}! Match: zork\n! Clean: b\nzork\n"
    GROUP = "! Group: {group}\n! Group phrasing: Fix the group.\n"

    def names(self, data, marker_list=None):
        return {(f["name"], f["lang"]): f["action"] for f in self.load(data, marker_list)["families"]}

    def user_file(self, data):
        folder = self.dir / "config" / "skinsuit"
        folder.mkdir(parents=True)
        (folder / "config.json").write_text(json.dumps(data))

    def test_a_group_sets_its_families_in_every_language(self):
        names = self.names({"families": {"tail-comment": "off"}})
        self.assertNotIn(("trailing-ing-analysis", "en"), names)
        self.assertNotIn(("trailing-participle", "fr"), names)
        self.assertIn(("em-dash", "en"), names)

    def test_a_family_key_overrides_its_group_in_one_file(self):
        for families in ({"staged-emphasis": "off", "dramatic-reveal": "remind"}, {"dramatic-reveal": "remind", "staged-emphasis": "off"}):
            with self.subTest(order=list(families)):
                names = self.names({"families": families})
                self.assertEqual(names["dramatic-reveal", "en"], "remind")
                self.assertNotIn(("cleft-emphasis", "en"), names)

    def test_the_group_of_a_later_file_overrides_a_family_of_an_earlier_one(self):
        self.user_file({"families": {"em-dash": "remind", "x-means-y": "off"}})
        names = self.names({"families": {"surface-marks": "off"}})
        self.assertNotIn(("em-dash", "en"), names)
        self.assertNotIn(("x-means-y", "en"), names)

    def test_the_family_of_a_later_file_overrides_a_group_of_an_earlier_one(self):
        self.user_file({"families": {"staged-emphasis": "off"}})
        names = self.names({"families": {"dramatic-reveal": "remind"}})
        self.assertEqual(names["dramatic-reveal", "en"], "remind")
        self.assertNotIn(("cleft-emphasis", "en"), names)

    def test_block_on_a_group_names_the_family_that_cannot_block(self):
        with self.assertRaisesRegex(ValueError, r"\.skinsuit\.json: family 'banned-vocab' cannot block.*'en'"):
            self.load({"families": {"stock-words": "block"}})

    def test_block_on_a_group_whose_lists_all_allow_it(self):
        self.user_file({"families": {"tail-comment": "remind"}})
        names = self.names({"families": {"tail-comment": "block"}})
        self.assertEqual((names["trailing-ing-analysis", "en"], names["trailing-participle", "fr"]), ("block", "block"))

    def test_a_user_list_joins_a_shipped_group(self):
        mine = self.LIST.format(name="mine", group=self.GROUP.format(group="surface-marks"))
        self.assertNotIn(("mine", "en"), self.names({"markers": {"en": ["mine.txt"]}, "families": {"surface-marks": "off"}}, mine))

    def test_a_user_list_brings_a_group(self):
        mine = self.LIST.format(name="mine", group=self.GROUP.format(group="my-group"))
        names = self.names({"markers": {"en": ["mine.txt"]}, "families": {"my-group": "off"}}, mine)
        self.assertNotIn(("mine", "en"), names)
        self.assertIn(("em-dash", "en"), names)

    def test_a_user_list_without_a_group_follows_the_group_of_its_name(self):
        mine = self.LIST.format(name="em-dash", group="")
        self.assertIn(("em-dash", "de"), self.names({"markers": {"de": ["mine.txt"]}}, mine))
        self.assertNotIn(("em-dash", "de"), self.names({"markers": {"de": ["mine.txt"]}, "families": {"surface-marks": "off"}}, mine))

    def test_a_second_group_for_a_name_fails_with_both_lists(self):
        mine = self.LIST.format(name="em-dash", group=self.GROUP.format(group="my-group"))
        with self.assertRaisesRegex(ValueError, r"mine\.txt: family 'em-dash' has the group 'my-group', and .*em-dash\.txt has 'surface-marks'"):
            self.load({"markers": {"de": ["mine.txt"]}}, mine)

    def test_a_second_group_fails_for_a_list_that_extends_a_shipped_family(self):
        mine = self.LIST.format(name="em-dash", group=self.GROUP.format(group="my-group"))
        with self.assertRaisesRegex(ValueError, r"mine\.txt: family 'em-dash' has the group 'my-group', and .*em-dash\.txt has 'surface-marks'"):
            self.load({"markers": {"en": ["mine.txt"]}}, mine)

    def test_a_list_that_extends_a_shipped_family_can_repeat_its_group(self):
        mine = self.LIST.format(name="em-dash", group=self.GROUP.format(group="surface-marks"))
        self.assertIn(("em-dash", "en"), self.names({"markers": {"en": ["mine.txt"]}}, mine))

    def test_the_group_of_a_family_comes_from_its_first_list_with_a_group(self):
        (self.dir / "first.txt").write_text(self.LIST.format(name="mine", group=""))
        mine = self.LIST.format(name="mine", group=self.GROUP.format(group="my-group"))
        markers = {"markers": {"en": ["first.txt", "mine.txt"]}}
        family = next(f for f in self.load(markers, mine)["families"] if f["name"] == "mine")
        self.assertEqual((family["group"], family["group_phrasing"]), ("my-group", "Fix the group."))
        self.assertNotIn(("mine", "en"), self.names({**markers, "families": {"my-group": "off"}}, mine))

    def clash(self, group, message, name="mine"):
        # One list per test: markers.load caches a list by its path.
        mine = self.LIST.format(name=name, group=self.GROUP.format(group=group) if group else "")
        with self.assertRaisesRegex(ValueError, message):
            self.load({"markers": {"en": ["mine.txt"]}}, mine)

    def test_a_group_with_the_name_of_a_shipped_family_names_both_lists(self):
        self.clash("em-dash", r"mine\.txt: the group 'em-dash' has the name of the family of .*em-dash\.txt")

    def test_a_group_with_the_name_of_a_parser_family_fails(self):
        self.clash("noun-stack", r"mine\.txt: the group 'noun-stack' has the name of a parser family")

    def test_a_group_with_the_name_of_its_own_family_fails(self):
        self.clash("mine", r"mine\.txt: the group 'mine' has the name of the family of .*mine\.txt")

    def test_a_family_from_before_the_groups_with_the_name_of_a_group_names_its_list(self):
        self.clash(None, r"banned-vocab\.txt: the group 'stock-words' has the name of the family of .*mine\.txt", name="stock-words")

    def test_a_group_leaves_the_parser_families_alone(self):
        settings = self.load({"families": {"stock-words": "off"}})
        self.assertEqual(settings["parser"], list(config.parser_families.FAMILIES))
        self.assertEqual(settings["file_parser"], list(config.parser_families.FAMILIES))


if __name__ == "__main__":
    unittest.main()
