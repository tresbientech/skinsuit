"""The settings of skinsuit.

The files are read in this order: ${XDG_CONFIG_HOME:-~/.config}/skinsuit/config.json,
then the first .skinsuit.json from the working folder upward. A later file
overrides `families` and `gate`; `bans` and `digest` add up.

{"bans": ["my-bans.json"], "families": {"em-dash": "off"}, "digest": "my-rules.md", "gate": "block"}
"""

import json
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bans  # noqa: E402
import parser_env  # noqa: E402

TYPES = {"bans": list, "families": dict, "digest": str, "gate": str}
ACTIONS = ("remind", "block", "off")
GATES = ("remind", "block")


def files(cwd):
    """The settings files; with cwd None, the user file only."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    user = pathlib.Path(base) / "skinsuit" / "config.json"
    found = [user] if user.is_file() else []
    if cwd is None:
        return found
    return found + [d / ".skinsuit.json" for d in (cwd, *cwd.parents) if (d / ".skinsuit.json").is_file()][:1]


def inside(path, name):
    """The file that a settings file names. A cloned project can carry a
    settings file, so a path must stay in the folder of that file."""
    target = (path.parent / name).resolve()
    if pathlib.PurePath(name).is_absolute() or not target.is_relative_to(path.parent.resolve()):
        raise ValueError(f"{path}: {name} is outside the folder of the settings file")
    return target


def load(cwd):
    """The families that are not off, each with its action, the stopwords of
    each language, the files to append to the Digest, and the gate mode.

    A person writes these files, so each value is checked, and an error names
    its file.
    """
    extra, digest, gate, choices = [], [], "remind", []
    for path in files(None if cwd is None else pathlib.Path(cwd)):
        def fail(problem):
            raise ValueError(f"{path}: {problem}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            fail(f"not valid JSON: {e}")
        if not isinstance(data, dict):
            fail("the settings must be a JSON object")
        for key in sorted(data):
            if key not in TYPES:
                fail(f"unknown key {key!r}")
            if not isinstance(data[key], TYPES[key]):
                fail(f"{key} must be a JSON {TYPES[key].__name__}")
        for name in data.get("bans", []):
            if not isinstance(name, str):
                fail("bans must be a list of file names")
            target = inside(path, name)
            try:
                for family in bans.load(target):
                    missing = [key for key in ("name", "lang", "phrasing") if key not in family]
                    if missing:
                        raise ValueError(f"a family lacks {', '.join(missing)}")
                    if family["name"] in parser_env.FAMILIES:
                        raise ValueError(f"the name {family['name']!r} belongs to a parser family")
                bans.stopwords(target)
            except (OSError, ValueError, KeyError, TypeError, re.error) as e:
                fail(f"bans file {name}: {type(e).__name__}: {e}")
            extra.append(target)
        for name, action in data.get("families", {}).items():
            if action not in ACTIONS:
                fail(f"family {name!r}: action {action!r} is not one of {', '.join(ACTIONS)}")
            choices.append((path, name, action))
        if "digest" in data:
            target = inside(path, data["digest"])
            if not target.is_file():
                fail(f"digest file {data['digest']} does not exist")
            digest.append(target)
        if "gate" in data:
            if data["gate"] not in GATES:
                fail(f"gate {data['gate']!r} is not one of {', '.join(GATES)}")
            gate = data["gate"]

    loaded = bans.load(*bans.FILES, *extra)
    by_name = {f["name"]: f for f in loaded}
    actions, parser_off = {}, set()
    for path, name, action in choices:
        if name in parser_env.FAMILIES:
            if action == "block":
                raise ValueError(f"{path}: family {name!r} cannot block: the hits of the parser only remind.")
            (parser_off.add if action == "off" else parser_off.discard)(name)
            continue
        if name not in by_name:
            raise ValueError(f"{path}: unknown family {name!r}")
        # "block" is optional in a ban file; a family without it only reminds.
        if action == "block" and not by_name[name].get("block"):
            raise ValueError(f"{path}: family {name!r} cannot block: its ban file does not set block to true."
                             " A family blocks only at 1 hit per 10,000 words or less: run evals/run.py corpus.")
        actions[name] = action
    families = [{**f, "action": actions.get(f["name"], "block" if f.get("block") else "remind")} for f in loaded]
    return {
        "families": [f for f in families if f["action"] != "off"],
        "stopwords": bans.stopwords(*bans.FILES, *extra),
        "digest": digest,
        "gate": gate,
        "parser": [name for name in parser_env.FAMILIES if name not in parser_off],
    }
