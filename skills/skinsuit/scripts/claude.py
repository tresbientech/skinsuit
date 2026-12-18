"""The hooks of Claude Code. Codex CLI shares its events and fields."""

import json
import os

import governed
import root

EVENTS = {"session-start": "SessionStart", "subagent-start": "SubagentStart", "edit": "PostToolUse", "reply": "Stop",
          "prompt": "UserPromptSubmit"}
# The edit tools of the host. The matcher of its edit hook is these names joined by |.
TOOLS = ("Edit", "Write")
WIRING = root.PLUGIN / ".claude-plugin" / "plugin.json"
# Claude Code runs Git Bash on Windows; the other hosts run PowerShell there.
POWERSHELL = False


def read(event, payload, entry):
    """The record of one event of Claude Code or Codex."""
    # The host writes the payload, so a field that it leaves out reads as None, and a missing prompt as "".
    # An edit keeps a missing cwd, so that edits.record logs the lost edit. The host runs the other hooks in the
    # project folder.
    record = {"session": payload.get("session_id"),
              "cwd": payload.get("cwd") if event == "edit" else payload.get("cwd") or os.getcwd()}
    # Claude Code and Codex add agent_id to the payload of a subagent, whose edits the Gate leaves out.
    if event == "edit" and "agent_id" in payload:
        record["subagent"] = True
    if event == "reply":
        record["reply"] = payload.get("last_assistant_message")
        # The host sets this flag on the Stop that follows a block.
        record["again"] = bool(payload.get("stop_hook_active"))
        # Claude Code sets this variable to 0 in a run that nobody attends, such as `claude -p`, where a question
        # ends the run.
        record["unattended"] = os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "0"
    if event == "prompt":
        record["prompt"] = payload.get("prompt", "")
    return record


def output(name, decision, out):
    """The JSON of a host with the fields of Claude Code, for the neutral result out of the host event name."""
    if out is None:
        return None
    data = {}
    if out.get("context"):
        data["hookSpecificOutput"] = {"hookEventName": name, "additionalContext": out["context"]}
    if out.get("block"):
        data["decision"], data["reason"] = decision, out["block"]
    if out.get("note"):
        data["systemMessage"] = out["note"]
    return data or None


def write(event, out):
    return output(EVENTS[event], "block", out)


def added(payload):
    """[(file path, added line texts)] of the PostToolUse payload of an Edit or a Write of Claude Code."""
    tool = payload["tool_name"]
    if tool not in TOOLS:
        raise ValueError(f"the edit hook of claude got the tool {tool!r}")
    response = payload["tool_response"]
    if tool == "Write" and response["type"] == "create":
        return [(payload["tool_input"]["file_path"], governed.lines(payload["tool_input"]["content"]))]
    if tool == "Write" and response["type"] != "update":
        raise ValueError(f"a Write of Claude Code has the type {response['type']!r}")
    lines = [line[1:].rstrip("\r") for hunk in response["structuredPatch"] for line in hunk["lines"] if line.startswith("+")]
    return [(payload["tool_input"]["file_path"], lines)]


def declared(path):
    """{host event: [command, ...]} of the hooks key of the wiring file at path."""
    hooks = json.loads(path.read_text(encoding="utf-8"))["hooks"]
    return {event: [h["command"] for group in groups for h in group["hooks"]] for event, groups in hooks.items()}
