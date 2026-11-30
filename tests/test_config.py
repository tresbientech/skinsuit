import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
COPULA = "The class serves as a base for the parser, and the tests of the module use it for the checks."
DASH = "The class is a base for the parser — and the tests of the module use it for the checks."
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
        self.env = {**os.environ, "XDG_STATE_HOME": str(self.root / "state"), "XDG_CONFIG_HOME": str(self.root / "config")}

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

    def test_family_without_block_only_reminds(self):
        self.write(self.user / "config.json", {"gate": "block"})
        self.assertIn("em-dash", self.reminder(DASH))

    def test_block_needs_block_true_in_the_ban_file(self):
        self.write(self.user / "config.json", {"families": {"em-dash": "block"}})
        self.assertIn("cannot block", self.hook("prompt", prompt="next")["systemMessage"])

    def test_remind_action_stops_a_block(self):
        self.write(self.user / "config.json", {"gate": "block", "families": {"copula-substitute": "remind"}})
        self.assertIn("copula-substitute", self.reminder(COPULA))

    def test_extra_language_family_and_digest(self):
        self.write(self.project / "de.json", {"lang": "de", "stopwords": "die der und für des sie den ist".split(), "families": [
            {"name": "basis-de", "lang": "de", "phrasing": "Nenne die Sache.", "patterns": ["(?i)\\bBasis\\b"]}]})
        (self.project / "rules.md").write_text("Write every date in ISO format.\n", encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"bans": ["de.json"], "digest": "rules.md"})
        self.assertIn("basis-de", self.reminder(GERMAN))
        context = self.hook("session-start", source="startup")["hookSpecificOutput"]["additionalContext"]
        self.assertTrue(context.startswith("Write every date in ISO format.\n"))
        self.assertTrue(context.rstrip().endswith('until the user sends "skinsuit".'))

    def test_bad_user_family_names_its_file(self):
        self.write(self.project / "mine.json", {"families": [{"name": "x", "patterns": ["x"]}]})
        self.write(self.project / ".skinsuit.json", {"bans": ["mine.json"]})
        message = self.hook("prompt", prompt="next")["systemMessage"]
        self.assertIn("mine.json", message)
        self.assertIn("lacks lang, phrasing", message)

    def test_long_digest_file_is_refused(self):
        (self.project / "rules.md").write_text("x" * 9000, encoding="utf-8")
        self.write(self.project / ".skinsuit.json", {"digest": "rules.md"})
        self.assertIn("over 10000", self.hook("session-start", source="startup")["systemMessage"])


if __name__ == "__main__":
    unittest.main()
