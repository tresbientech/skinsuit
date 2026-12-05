"""Wire skinsuit into a host that no plugin manifest can wire.

install.py gemini --remove                         the hooks of an old install, from the settings of Gemini CLI
install.py cursor [--project PATH] [--remove]      the Digest, as a rule of the project
install.py copilot [--remove]                      the Digest, in the personal instructions

The extension of Gemini CLI brings its own hooks, so `gemini` has no install. Older
installs wrote hooks that run hook.py into the settings, and --remove strips them.

The first install keeps the original bytes of the file. --remove puts them back
when nobody changed the file since; otherwise it removes only the part of
skinsuit. The Digest is copied, so run the install again after an update.
"""

import argparse
import base64
import hashlib
import json
import os
import pathlib
import sys

import config
import hook

BEGIN, END = b"<!-- skinsuit:begin -->\n", b"<!-- skinsuit:end -->\n"
CURSOR_RULE = b"---\ndescription: Plain text without AI tells\nalwaysApply: true\n---\n\n"
NOTES = {
    "cursor": "Cursor applies the rule to every chat of this project.",
    "copilot": "Copilot CLI reads the instructions when a session starts.",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strip_gemini(data):
    """The settings without the hooks of an old install: the entries of BeforeAgent and AfterAgent that run hook.py."""
    hooks = data.get("hooks", {})
    for event in hook.HOSTS["gemini"]["events"].values():
        groups = [{**g, "hooks": [h for h in g["hooks"] if hook.MARK not in h.get("command", "")]} for g in hooks.get(event, [])]
        groups = [g for g in groups if g["hooks"]]
        if groups:
            hooks[event] = groups
        else:
            hooks.pop(event, None)
    if "hooks" in data and not hooks:
        del data["hooks"]
    return data


def remove_gemini():
    path = pathlib.Path(os.path.expanduser("~")) / ".gemini" / "settings.json"
    if not path.is_file():
        print(f"{path} does not exist")
        return 0
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        # The settings of Gemini CLI may have comments, which this script cannot keep.
        print(f"{path} is not plain JSON, so it stays as it is. Remove by hand the entries of {', '.join(hook.HOSTS['gemini']['events'].values())} "
              f"whose command has {hook.MARK}.")
        return 1
    stripped = strip_gemini(json.loads(json.dumps(data)))
    if stripped == data:
        print(f"{path} has no entry of skinsuit")
        return 0
    write(path, (json.dumps(stripped, indent=2) + "\n").encode("utf-8"))
    print(f"removed skinsuit from {path}")
    return 0


def cursor(project):
    text = hook.digest(config.load(project)).encode("utf-8")
    return {"path": project / ".cursor" / "rules" / "skinsuit.mdc", "build": lambda raw: CURSOR_RULE + text, "whole": True}


def copilot():
    def strip(raw):
        if raw is None:
            return None
        start, end = raw.find(BEGIN), raw.find(END)
        if start < 0 or end < start:
            return raw
        before = raw[:start]
        rest = (before[:-1] if before.endswith(b"\n\n") else before) + raw[end + len(END):]
        return rest or None

    def build(raw):
        base = strip(raw)
        # The file applies to every repository, so a project's settings stay out of it.
        block = BEGIN + hook.digest(config.load(None)).encode("utf-8") + END
        return block if base is None else base + (b"\n" if base.endswith(b"\n") else b"\n\n") + block

    home = pathlib.Path(os.environ.get("COPILOT_HOME") or pathlib.Path(os.path.expanduser("~")) / ".copilot")
    return {"path": home / "copilot-instructions.md", "build": build, "strip": strip, "whole": False}


def write(path, data):
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".skinsuit-tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def encode(data):
    return base64.b64encode(data).decode() if data is not None else None


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("host", choices=("gemini", "cursor", "copilot"))
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--project", type=pathlib.Path, default=pathlib.Path.cwd(), help="the project of a Cursor rule")
    args = ap.parse_args(argv)
    if args.host == "gemini":
        if not args.remove:
            ap.error("gemini has only --remove: the extension brings its hooks")
        return remove_gemini()
    handler = {"cursor": lambda: cursor(args.project), "copilot": copilot}[args.host]()
    path = handler["path"].resolve()
    record = hook.state_dir() / "install" / f"{sha(str(path).encode())[:16]}.json"
    raw = path.read_bytes() if path.is_file() else None
    saved = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None
    untouched = saved is not None and raw is not None and sha(raw) == saved["written"]

    if args.remove:
        if untouched:
            original = saved["original"]
            write(path, base64.b64decode(original) if original is not None else None)
        elif raw is not None and handler["whole"]:
            sys.exit(f"{path} changed since skinsuit wrote it, so it stays. Delete it by hand.")
        elif raw is not None:
            stripped = handler["strip"](raw)
            if stripped != raw:
                write(path, stripped)
        record.unlink(missing_ok=True)
        print(f"removed skinsuit from {path}")
        return 0

    wanted = handler["build"](raw)
    if wanted == raw:
        print(f"{path} already has skinsuit")
        return 0
    if handler["whole"] and raw is not None and not untouched:
        sys.exit(f"{path} exists and skinsuit did not write it, so it stays.")
    if saved is None:
        saved = {"path": str(path), "original": encode(raw)}
    elif not untouched:
        # The file changed since the last install: its new state is the one to give back.
        saved["original"] = encode(handler["strip"](raw)) if raw is not None else None
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({**saved, "written": sha(wanted)}), encoding="utf-8")
    write(path, wanted)
    print(f"wrote skinsuit to {path}\n{NOTES[args.host]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
