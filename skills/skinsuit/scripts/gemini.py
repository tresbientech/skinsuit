"""The hooks of Gemini CLI. It reads the Digest from GEMINI.md, so it has no session-start, and it has no event at
the start of a subagent."""

import os

import governed
import root
from claude import declared, output  # noqa: F401

EVENTS = {"edit": "AfterTool", "reply": "AfterAgent", "prompt": "BeforeAgent"}
TOOLS = ("write_file", "replace")
WIRING = root.PLUGIN / "hooks" / "hooks.json"
POWERSHELL = True


def read(event, payload, entry):
    """The record of one event of Gemini CLI."""
    # The host writes the payload, so a field that it leaves out reads as None, and a missing prompt as "".
    # An edit keeps a missing cwd, so that edits.record logs the lost edit. The host runs the other hooks in the
    # project folder.
    record = {"session": payload.get("session_id"),
              "cwd": payload.get("cwd") if event == "edit" else payload.get("cwd") or os.getcwd()}
    if event == "reply":
        record["reply"] = payload.get("prompt_response")
        # A tool call during the retry after a block ends on a Stop without this flag, so the block stays in the
        # state until the next prompt of the user.
        record["again"] = bool(payload.get("stop_hook_active"))
    if event == "prompt":
        record["prompt"] = payload.get("prompt", "")
    return record


def write(event, out):
    return output(EVENTS[event], "deny", out)


def added(payload):
    """[(file path, added line texts)] of the AfterTool payload of a write_file or a replace call of Gemini CLI."""
    tool = payload["tool_name"]
    if tool not in TOOLS:
        raise ValueError(f"the edit hook of gemini got the tool {tool!r}")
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
