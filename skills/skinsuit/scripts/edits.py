"""The journal of the edits of a turn: the lines that each edit call added to a Markdown file.

The edit hook writes one file per call into the folder of the session, and the Stop hook
takes them all. A host can run several edit calls at once, and their hooks with them, so no
two calls write to the same file.
"""

import json
import os
import pathlib
import uuid


def journal(state):
    """The folder of the edits of the session whose state file is state."""
    return state.with_suffix(".edits")


def lines(text):
    """The lines of a text, counted as governed.flat counts them."""
    return text.replace("\r\n", "\n").split("\n")


def claude_added(payload):
    """(file path, added line texts) of the PostToolUse payload of an Edit or a Write of Claude Code."""
    tool, response = payload["tool_name"], payload["tool_response"]
    if tool not in ("Edit", "Write"):
        raise ValueError(f"the edit hook of Claude Code got the tool {tool!r}")
    if tool == "Write" and response["type"] == "create":
        return payload["tool_input"]["file_path"], lines(payload["tool_input"]["content"])
    if tool == "Write" and response["type"] != "update":
        raise ValueError(f"a Write of Claude Code has the type {response['type']!r}")
    added = [line[1:].rstrip("\r") for hunk in response["structuredPatch"] for line in hunk["lines"] if line.startswith("+")]
    return payload["tool_input"]["file_path"], added


ADDED = {"claude": claude_added}


def record(host, payload, folder):
    """Write the added lines of one edit call into folder, and return their count.

    The count is 0 for a file that is not Markdown or not under the folder of the session.
    """
    name, added = ADDED[host](payload)
    cwd = pathlib.Path(payload["cwd"]).resolve()
    path = (cwd / name).resolve()
    texts = [text for text in added if text.strip()]
    if path.suffix != ".md" or not path.is_relative_to(cwd) or not texts:
        return 0
    folder.mkdir(mode=0o700, exist_ok=True)
    temp = folder / f".{uuid.uuid4().hex}"
    # The file has text of the session, so only the owner may read it.
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", errors="replace") as f:
        json.dump({"path": str(path), "name": path.relative_to(cwd).as_posix(), "added": texts}, f, ensure_ascii=False)
    os.replace(temp, folder / f"{temp.name[1:]}.json")
    return len(texts)


def take(folder):
    """{path: (name, added texts)} of the edits in folder, which it deletes.

    Each file is deleted before it is parsed, so that a broken file gives one error. A file
    that an edit hook writes after the listing waits for the next take.
    """
    found = {}
    for item in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        text = item.read_text(encoding="utf-8")
        item.unlink()
        entry = json.loads(text)
        found.setdefault(pathlib.Path(entry["path"]), (entry["name"], set()))[1].update(entry["added"])
    return found
