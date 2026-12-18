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


def record(cwd, found, folder):
    """Write the added lines of one edit call into folder, one file per edited file, and return their count.

    found is the result of added of the host module: [(file path, added line texts)]. A file that is not
    Markdown or not under cwd counts 0. With folder None, it writes nothing and only counts.
    """
    if cwd is None:
        raise ValueError("the edit has no project folder, so its lines are lost")
    cwd = pathlib.Path(cwd).resolve()
    count = 0
    for name, added in found:
        path = (cwd / name).resolve()
        texts = [text for text in added if text.strip()]
        if path.suffix != ".md" or not path.is_relative_to(cwd) or not texts:
            continue
        count += len(texts)
        if folder is None:
            continue
        folder.mkdir(mode=0o700, exist_ok=True)
        temp = folder / f".{uuid.uuid4().hex}"
        # The file has text of the session, so only the owner may read it.
        with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8", errors="replace") as f:
            json.dump({"path": str(path), "name": path.relative_to(cwd).as_posix(), "added": texts}, f, ensure_ascii=False)
        os.replace(temp, folder / f"{temp.name[1:]}.json")
    return count


def take(folder, keep=False):
    """{path: (name, added texts)} of the edits in folder, which it deletes unless keep is true.

    Each file is deleted before it is parsed, so that a broken file gives one error. A file
    that an edit hook writes after the listing waits for the next take.
    """
    found = {}
    for item in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        text = item.read_text(encoding="utf-8")
        if not keep:
            item.unlink()
        entry = json.loads(text)
        found.setdefault(pathlib.Path(entry["path"]), (entry["name"], set()))[1].update(entry["added"])
    return found
