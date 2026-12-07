"""The hooks of Codex CLI, which sends the events and fields of Claude Code."""

import governed
import root
from claude import EVENTS, declared, read, write  # noqa: F401

TOOLS = ("apply_patch",)
WIRING = root.PLUGIN / "hooks" / "codex.json"
POWERSHELL = True


def added(payload):
    """[(file path, added line texts)] of the PostToolUse payload of an apply_patch call of Codex.

    The parser of Codex allows whitespace around a marker, except inside an Update section, where an
    indented marker is a line of context. Codex fires the hook only after a patch applies.
    """
    tool = payload["tool_name"]
    if tool not in TOOLS:
        raise ValueError(f"the edit hook of codex got the tool {tool!r}")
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
