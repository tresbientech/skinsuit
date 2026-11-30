import pathlib
import subprocess
import sys
import unittest

LANG = pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts" / "lang.py"

ENGLISH = "The hook reads the reply from the host, and it stores the hits for the next prompt of the session."
FRENCH = "Le hook lit la réponse de l'hôte, et il garde les erreurs pour la prochaine demande de la session."


def detect(text):
    return subprocess.run([sys.executable, str(LANG)], input=text, capture_output=True, text=True, check=True).stdout.strip()


class LangTest(unittest.TestCase):
    def test_english(self):
        self.assertEqual(detect(ENGLISH), "en")

    def test_french(self):
        self.assertEqual(detect(FRENCH), "fr")

    def test_short_reply_has_no_language(self):
        self.assertEqual(detect("It is not a bug, it is the expected order."), "None")

    def test_code_does_not_count(self):
        self.assertEqual(detect("```\n" + ENGLISH + "\n```\nLe fichier est là."), "None")

    def test_a_tie_has_no_language(self):
        self.assertEqual(detect("the the the the the the the the le le le le le le le le"), "None")


if __name__ == "__main__":
    unittest.main()
