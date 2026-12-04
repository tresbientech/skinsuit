"""The journal of the edits of a turn: the lines that each edit call added to a Markdown file.

The edit hook writes one file per call into the folder of the session, and the Stop hook
takes them all. A host can run several edit calls at once, and their hooks with them, so no
two calls write to the same file.
"""

import json
import os
import pathlib
import uuid

import governed


def journal(state):
    """The folder of the edits of the session whose state file is state."""
    return state.with_suffix(".edits")


# The edit tools of each host. The matcher of the edit hook of a host is these names joined by |.
TOOLS = {"claude": ("Edit", "Write"), "codex": ("apply_patch",), "gemini": ("write_file", "replace")}


def claude_added(payload):
    """[(file path, added line texts)] of the PostToolUse payload of an Edit or a Write of Claude Code."""
    tool, response = payload["tool_name"], payload["tool_response"]
    if tool == "Write" and response["type"] == "create":
        return [(payload["tool_input"]["file_path"], governed.lines(payload["tool_input"]["content"]))]
    if tool == "Write" and response["type"] != "update":
        raise ValueError(f"a Write of Claude Code has the type {response['type']!r}")
    added = [line[1:].rstrip("\r") for hunk in response["structuredPatch"] for line in hunk["lines"] if line.startswith("+")]
    return [(payload["tool_input"]["file_path"], added)]


def codex_added(payload):
    """[(file path, added line texts)] of the PostToolUse payload of an apply_patch call of Codex.

    The parser of Codex allows whitespace around a marker, except inside an Update section, where an
    indented marker is a line of context. Codex fires the hook only after a patch applies.
    """
    found, path, update = {}, None, False
    for line in governed.lines(payload["tool_input"]["command"]):
        marker, _, name = (line.rstrip() if update else line.strip()).partition(": ")
        if marker in ("*** Add File", "*** Update File", "*** Move to"):
            path, update = name.strip(), marker != "*** Add File"
        elif marker == "*** Delete File":
            path, update = None, False
        elif line.startswith("+") and path:
            found.setdefault(path, []).append(line[1:])
    return list(found.items())


def gemini_added(payload):
    """[(file path, added line texts)] of the AfterTool payload of a write_file or a replace call of Gemini CLI."""
    response = payload["tool_response"]
    if response.get("error"):
        return []
    display = response["returnDisplay"]
    # A replace that creates a file returns "Created <path>" and no diff.
    if isinstance(display, str):
        return [(payload["tool_input"]["file_path"], governed.lines(payload["tool_input"]["new_string"]))]
    diff = governed.lines(display["fileDiff"])
    # A write of the same text, or of an empty file, has a diff with a header and no hunk.
    start = next((i for i, line in enumerate(diff) if line.startswith("@@")), len(diff))
    return [(display["filePath"], [line[1:] for line in diff[start:] if line.startswith("+")])]


ADDED = {"claude": claude_added, "codex": codex_added, "gemini": gemini_added}


def record(host, payload, folder):
    """Write the added lines of one edit call into folder, one file per edited file, and return their count.

    A file that is not Markdown or not under the folder of the session counts 0.
    """
    if payload["tool_name"] not in TOOLS[host]:
        raise ValueError(f"the edit hook of {host} got the tool {payload['tool_name']!r}")
    cwd = pathlib.Path(payload["cwd"]).resolve()
    count = 0
    for name, added in ADDED[host](payload):
        path = (cwd / name).resolve()
        texts = [text for text in added if text.strip()]
        if path.suffix != ".md" or not path.is_relative_to(cwd) or not texts:
            continue
        folder.mkdir(mode=0o700, exist_ok=True)
        temp = folder / f".{uuid.uuid4().hex}"
        # The file has text of the session, so only the owner may read it.
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", errors="replace") as f:
            json.dump({"path": str(path), "name": path.relative_to(cwd).as_posix(), "added": texts}, f, ensure_ascii=False)
        os.replace(temp, folder / f"{temp.name[1:]}.json")
        count += len(texts)
    return count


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
