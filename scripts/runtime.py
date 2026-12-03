"""The parser runtime: skinsuit-parser LOGIC MODEL INPUT OUTPUT.

It runs readability.py from the LOGIC folder, which is the scripts folder of the plugin.
The build bundles WordNet and the libraries of the logic, and none of the logic.
"""

import pathlib
import sys

import nltk

logic, model, src, out = sys.argv[1:]
nltk.data.path.insert(0, str(pathlib.Path(sys._MEIPASS) / "nltk_data"))
sys.path.insert(0, logic)
import readability  # noqa: E402

readability.job(model, src, out)
