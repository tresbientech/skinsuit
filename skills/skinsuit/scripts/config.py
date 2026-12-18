"""The settings of skinsuit.

The files are read in this order: ${XDG_CONFIG_HOME:-~/.config}/skinsuit/config.json,
then the first .skinsuit.json from the working folder upward. A later file
overrides `families`, `gate` and `files`; the lists of `markers` and `digest` add up.
`markers` has one list of files per language, or per `any`.

{"markers": {"en": ["my-markers.txt"]}, "families": {"em-dash": "reply-only", "staged-emphasis": "off"}, "digest": "my-rules.md", "gate": "block", "files": "ask"}

settings files ask|fix|remind    save the answer for the hits in files, in the user file
"""

import itertools
import json
import os
import pathlib
import sys
import uuid

import markers
import parser_families

TYPES = {"markers": dict, "families": dict, "digest": str, "gate": str, "files": str}
# reply-only turns a family off for the lines that a turn adds to files, and keeps its default action for replies.
ACTIONS = ("remind", "block", "off", "reply-only")
GATES = ("remind", "block")
# What the Gate does on a hit in the lines that a turn added to a file.
FILES = ("ask", "fix", "remind")


def user_path():
    """The path of the user settings file, whether or not it exists."""
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return pathlib.Path(base) / "skinsuit" / "config.json"


def files(cwd):
    """The settings files that exist; with cwd None, the user file only."""
    user = user_path()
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


def is_stopwords(path):
    """True when the header of a file, the lines before the first line that does not start with !, has a Script key and no Family key."""
    keys = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("!"):
            break
        keys.append(line.strip()[1:].partition(":")[0].strip())
    return "Script" in keys and "Family" not in keys


def groups_of(lists):
    """The family names of each group, from the family of each list before the merge, which drops the header
    of a later list of a name and language.

    A person writes a user list, so its group is checked: a name has one group over its lists, and a group
    has no name of a family."""
    groups, by_name = {}, {}
    for f in lists:
        by_name.setdefault(f["name"], []).append(f)
    for name, families in by_name.items():
        declared = [f for f in families if f["group"]]
        if not declared:
            continue
        first, group = declared[0], declared[0]["group"]
        for f in declared:
            if f["group"] != group:
                raise ValueError(f"{f['path']}: family {name!r} has the group {f['group']!r}, and {first['path']} has {group!r}")
        if group in parser_families.FAMILIES:
            raise ValueError(f"{first['path']}: the group {group!r} has the name of a parser family")
        if group in by_name:
            raise ValueError(f"{first['path']}: the group {group!r} has the name of the family of {by_name[group][0]['path']}")
        groups.setdefault(group, []).append(name)
    return groups


def load(cwd):
    """The families that are not off, each with its action, the stopwords of
    each language, the files to append to the Digest, and the gate mode.

    A person writes these files, so each value is checked, and an error names
    its file.
    """
    extra, words, digest, gate, choices, file_mode = [], [], [], "remind", [], "ask"
    keys, languages = [], {"any", *(p.stem for p in markers.STOPWORDS)}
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
                fail(f"unknown key {key!r}" + (': use "markers", keyed by language' if key == "bans" else ""))
            if not isinstance(data[key], TYPES[key]):
                fail(f"{key} must be a JSON {TYPES[key].__name__}")
        for lang, names in sorted(data.get("markers", {}).items()):
            if not isinstance(names, list):
                fail(f"markers {lang!r} must be a list of file names")
            for name in names:
                if not isinstance(name, str):
                    fail(f"markers {lang!r} must be a list of file names")
                target = inside(path, name)
                try:
                    if is_stopwords(target):
                        own = markers.read_stopwords(target)["lang"]
                        if lang == "any" or own != lang:
                            raise ValueError(f"a stopword file goes under its own language: its Lang is {own!r}, the key is {lang!r}")
                        words.append(target)
                        languages.add(own)
                        continue
                    for family in markers.load((target, lang)):
                        if family["name"] in parser_families.FAMILIES:
                            raise ValueError(f"the name {family['name']!r} belongs to a parser family")
                except (OSError, ValueError) as e:
                    fail(f"markers {lang!r} file {name}: {type(e).__name__}: {e}")
                extra.append((target, lang))
                keys.append((path, lang))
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
        if "files" in data:
            if problem := files_problem(data["files"]):
                fail(problem)
            file_mode = data["files"]

    for path, lang in keys:
        if lang not in languages:
            raise ValueError(f"{path}: markers {lang!r} is not `any` nor a language with stopwords")
    lists = markers.load(*markers.LISTS, *extra)
    groups = groups_of(lists)
    loaded = markers.merge(lists)
    by_name = {}
    for f in loaded:
        by_name.setdefault(f["name"], []).append(f)
    actions, parser_actions = {}, {}
    for path, of_file in itertools.groupby(choices, key=lambda choice: choice[0]):
        # The group keys of a file apply first, so that a family key of that file overrides its group.
        for _, name, action in sorted(of_file, key=lambda choice: choice[1] not in groups):
            if name in parser_families.FAMILIES:
                if action == "block":
                    raise ValueError(f"{path}: family {name!r} cannot block: the hits of the parser only remind.")
                parser_actions[name] = action
                continue
            if name not in by_name and name not in groups:
                hint = f": a family has no language suffix, use {name[:-3]!r}" if name.endswith("-fr") else ""
                raise ValueError(f"{path}: unknown family or group {name!r}{hint}")
            for family in groups.get(name, [name]):
                if action == "block":
                    for f in by_name[family]:
                        if not f["block"]:
                            raise ValueError(f"{path}: family {family!r} cannot block: its marker list in {f['lang']!r} does not set Block to true.")
                actions[family] = action
    families, file_families = [], []
    for f in loaded:
        chosen = actions.get(f["name"])
        if chosen == "off":
            continue
        families.append({**f, "action": chosen if chosen in ("block", "remind") else "block" if f["block"] else "remind"})
        if chosen != "reply-only":
            file_families.append(families[-1])
    return {
        "exceptions": tuple(p for f in loaded for p in f["exceptions"]),
        "families": families,
        "file_families": file_families,
        "stopwords": (*markers.STOPWORDS, *words),
        "digest": digest,
        "gate": gate,
        "files": file_mode,
        "parser": [name for name in parser_families.FAMILIES if parser_actions.get(name) != "off"],
        "file_parser": [name for name in parser_families.FAMILIES if parser_actions.get(name) not in ("off", "reply-only")],
    }


def files_problem(value):
    """The error for a value of `files`, or None when it is valid."""
    return None if value in FILES else f"files {value!r} is not one of {', '.join(FILES)}"


def save_files(value):
    """Set `files` in the user settings file, keep its other keys, and return its path."""
    if problem := files_problem(value):
        raise ValueError(problem)
    # The user file can be a link into a folder of dotfiles: the rename goes next to its target.
    path = user_path().resolve()
    data = {}
    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as e:
            raise ValueError(f"{path}: not valid JSON, so it stays as it is: {e}") from None
        if not isinstance(data, dict):
            raise ValueError(f"{path}: the settings must be a JSON object, so the file stays as it is")
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{uuid.uuid4().hex}.json")
    try:
        temp.write_text(json.dumps({**data, "files": value}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(temp, path)
    except OSError:  # a full disk, or on Windows a hook that has the file open at that moment
        temp.unlink(missing_ok=True)
        raise
    return path


def main(args):
    """`settings files VALUE`: save the answer, and say when a project file overrides it here."""
    if len(args) != 2 or args[0] != "files":
        print(__doc__, file=sys.stderr)
        return 2
    try:
        path = save_files(args[1])
    except (OSError, ValueError) as e:
        print(f"skinsuit: {e}", file=sys.stderr)
        return 1
    print(f"files: {args[1]}, saved in {path}")
    try:
        here = load(os.getcwd())["files"]
    except (OSError, ValueError) as e:  # a person writes the project file
        print(f"skinsuit: the settings of this folder do not load: {e}", file=sys.stderr)
        return 1
    if here != args[1]:
        print(f"a .skinsuit.json of this project sets files to {here!r}, which applies in this folder")
    return 0
