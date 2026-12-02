"""The installed parts of the parser: its runtime, a frozen executable, and its model folder.

<data>/parser/installed.json is {"runtime": ID, "model": ID}. The runtime is at
<data>/parser/runtime/<ID>/skinsuit-parser and the model at <data>/parser/model/<ID>/.
Standard library only.
"""

import json
import os
import pathlib
import re
import sys

# Under python -I, the directory of this script is not on the import path.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import parser_env  # noqa: E402
import root  # noqa: E402

ID = re.compile(r"[0-9a-f]+")


def parts():
    """(runtime executable, model folder), or None when no parts are installed."""
    installed = parser_env.root() / "installed.json"
    if not installed.is_file():
        return None
    ids = json.loads(installed.read_text(encoding="utf-8"))
    # The ID becomes a path, and a person can edit the file.
    for name in ("runtime", "model"):
        if not ID.fullmatch(ids[name]):
            raise ValueError(f"{installed}: {name} is not lowercase hex: {ids[name]!r}")
    exe = "skinsuit-parser.exe" if os.name == "nt" else "skinsuit-parser"
    return parser_env.root() / "runtime" / ids["runtime"] / exe, parser_env.root() / "model" / ids["model"]


def command(installed, src, out):
    """The command that parses the JSON list of texts in src and writes the findings to out."""
    runtime, model = installed
    return [runtime, root.SKILL / "scripts", model, src, out]
