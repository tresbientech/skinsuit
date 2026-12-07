"""Antigravity wire-protocol translation for skinsuit hooks."""

import difflib
import json
import pathlib

import governed
import root

EVENTS = {
    "session-start": "SessionStart",
    "edit": "PostToolUse",
    "reply": "Stop",
    "prompt": "PreInvocation",
}
TOOLS = ("write_file", "edit_file")
WIRING = root.PLUGIN / "hooks.json"
POWERSHELL = True


def session_id(payload):
    """The conversation identifier from an Antigravity hook payload."""
    return payload.get("conversationId")


def workspace_cwd(payload):
    """The project folder from an Antigravity hook payload, or None.

    Antigravity runs hook commands with the plugin root as working directory,
    so os.getcwd() is never a workspace fallback here.
    """
    cwd = payload.get("cwd")
    if cwd:
        return cwd
    paths = payload.get("workspacePaths")
    if isinstance(paths, list) and paths and isinstance(paths[0], str) and paths[0]:
        return paths[0]
    return None


def read(event, payload, entry):
    """The record of one event of Antigravity. A Stop has no reply text, so read takes it from the transcript."""
    record = {"session": session_id(payload), "cwd": workspace_cwd(payload)}
    if event not in ("reply", "prompt"):
        return record
    # Antigravity writes the payload: a field that it leaves out reads as None, and the prompt is checked before
    # use. A Stop has the prompt too, for blocked_input.
    prompt = payload.get("lastUserInput")
    record["prompt"] = prompt if isinstance(prompt, str) else ""
    if event == "prompt":
        user = latest_user_turn(payload.get("transcriptPath"))
        record["turn"] = user if user is not None else payload.get("initialNumSteps")
        record["turn_guessed"] = user is None
        return record
    reason = payload.get("terminationReason")
    if reason not in (None, "", "NO_TOOL_CALL"):
        entry["termination"] = reason
        record["aborted"] = True
        return record
    record["reply"], record["step"] = read_reply(payload.get("transcriptPath"), entry)
    record["again"] = bool(payload.get("continuationActive"))
    # A Stop without a block ends the turn, and the block of the turn with it.
    record["turn_ends"] = True
    return record


def _is_user_record(rec):
    src = rec.get("source")
    return rec.get("type") == "USER_INPUT" or (isinstance(src, str) and src.startswith("USER"))


def _parse_line(raw):
    """The JSON object of one transcript line, or None. Antigravity writes the transcript, and a line that it is
    still writing fails to parse."""
    raw = raw.rstrip(b"\r")
    if not raw:
        return None
    try:
        rec = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        return None
    return rec if isinstance(rec, dict) else None


def _iter_reverse_jsonl(path, chunk_size=65536):
    """Yield parsed JSON dict records from path newest-first using bounded raw-byte chunks."""
    with path.open("rb") as f:
        f.seek(0, 2)
        pos = f.tell()
        carry = b""
        while pos > 0:
            read_size = min(chunk_size, pos)
            pos -= read_size
            f.seek(pos)
            buf = f.read(read_size) + carry
            lines = buf.split(b"\n")
            carry = lines[0]
            for raw in reversed(lines[1:]):
                rec = _parse_line(raw)
                if rec is not None:
                    yield rec
        rec = _parse_line(carry)
        if rec is not None:
            yield rec


def latest_user_turn(transcript_path):
    """[step_index, created_at] of the latest user record in transcript_path, or None."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return None
    path = pathlib.Path(transcript_path)
    if not path.is_file():
        return None
    for rec in _iter_reverse_jsonl(path):
        if _is_user_record(rec):
            step = rec.get("step_index")
            created = rec.get("created_at")
            if step is not None or created is not None:
                return [step, created]
            return None
    return None


def _lookup_full_content(transcript_path, step_index):
    """Find untruncated content for step_index in sibling transcript_full.jsonl, or None."""
    if step_index is None:
        return None
    full = transcript_path.with_name("transcript_full.jsonl")
    if not full.is_file():
        return None
    for rec in _iter_reverse_jsonl(full):
        if _is_user_record(rec):
            break
        if rec.get("source") == "MODEL" and rec.get("type") == "PLANNER_RESPONSE" and rec.get("step_index") == step_index:
            content = rec.get("content")
            return content if isinstance(content, str) else None
    return None


def read_reply(transcript_path, entry):
    """Return (reply_text_or_None, step_index) of the latest MODEL PLANNER_RESPONSE in this turn."""
    if not isinstance(transcript_path, str) or not transcript_path:
        return None, None
    path = pathlib.Path(transcript_path)
    if not path.is_file():
        return None, None
    for rec in _iter_reverse_jsonl(path):
        if _is_user_record(rec):
            break
        if rec.get("source") == "MODEL" and rec.get("type") == "PLANNER_RESPONSE":
            step = rec.get("step_index")
            content = rec.get("content")
            truncated = rec.get("truncated_fields")
            if isinstance(truncated, list) and "content" in truncated:
                full = _lookup_full_content(path, step)
                if full is not None:
                    content = full
                else:
                    entry["transcript_truncated"] = True
            if not isinstance(content, str) or not content:
                return None, step
            return content, step
    return None, None


def write(event, out):
    """The JSON of Antigravity for the neutral result out. Antigravity reads {} as no change."""
    out = out or {}
    if event == "reply" and out.get("block"):
        return {"decision": "continue", "reason": out["block"]}
    steps = []
    if event in ("session-start", "prompt") and out.get("context"):
        steps.append({"systemMessage": {"systemMessage": out["context"]}})
    if event in ("session-start", "prompt") and out.get("note"):
        steps.append({"systemMessage": {"systemMessage": "", "metadata": {"user_markdown": out["note"]}}})
    return {"injectSteps": steps} if steps else {}


def declared(path):
    """{host event: [command, ...]} of the named hook skinsuit in the root hooks.json at path.

    An event has flat handlers, or a group with a matcher and its handlers under hooks.
    """
    events = json.loads(path.read_text(encoding="utf-8"))["skinsuit"]
    return {event: [h["command"] for item in items for h in item.get("hooks", [item])] for event, items in events.items()}


def tool_name(payload):
    """The tool name from an Antigravity PostToolUse payload, or None."""
    call = payload.get("toolCall")
    return call.get("name") if isinstance(call, dict) else None


def _norm_newlines(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _read_workspace_md(payload, path):
    """Read path on disk only when it is a Markdown file inside the Antigravity workspace."""
    raw_cwd = workspace_cwd(payload)
    if raw_cwd is None:
        return None
    cwd = pathlib.Path(raw_cwd).resolve()
    resolved = (cwd / path).resolve()
    if resolved.suffix != ".md" or not resolved.is_relative_to(cwd) or not resolved.is_file():
        return None
    return _norm_newlines(resolved.read_text(encoding="utf-8", errors="replace"))


def _diff_added(old_lines, new_lines):
    matcher = difflib.SequenceMatcher(None, old_lines, new_lines, autojunk=False)
    added = []
    for tag, _, _, j1, j2 in matcher.get_opcodes():
        if tag in ("replace", "insert"):
            added.extend(new_lines[j1:j2])
    return added


def _expand_partial_edit(target, replacement, file_text):
    target_norm = _norm_newlines(target)
    replacement_norm = _norm_newlines(replacement)
    added = _diff_added(governed.lines(target_norm), governed.lines(replacement_norm))
    if file_text is None or not replacement_norm:
        return added
    ranges = {}
    start = 0
    while True:
        idx = file_text.find(replacement_norm, start)
        if idx < 0:
            break
        line_start = file_text.rfind("\n", 0, idx) + 1
        line_end = file_text.find("\n", idx + len(replacement_norm))
        if line_end < 0:
            line_end = len(file_text)
        prefix = file_text[line_start:idx]
        suffix = file_text[idx + len(replacement_norm):line_end]
        reconstructed = tuple(_diff_added(governed.lines(prefix + target_norm + suffix),
                                          governed.lines(prefix + replacement_norm + suffix)))
        ranges.setdefault((line_start, line_end), set()).add(reconstructed)
        if len(ranges) > 1:
            return added
        start = idx + 1
    if len(ranges) == 1:
        diffs = next(iter(ranges.values()))
        if len(diffs) == 1:
            return list(next(iter(diffs)))
    return added


def added(payload):
    """[(file path, added line texts)] of the PostToolUse payload of a write_file or an edit_file of Antigravity."""
    if payload.get("error"):
        return []
    name = tool_name(payload)
    if name not in TOOLS:
        raise ValueError(f"the edit hook of antigravity got the tool {name!r}")
    # Antigravity writes the arguments, so each one is checked before use.
    args = payload["toolCall"].get("args")
    if not isinstance(args, dict):
        return []
    path = args.get("Path")
    if not isinstance(path, str) or not path:
        return []
    if name == "write_file":
        content = args.get("Content")
        if not isinstance(content, str):
            return []
        content_norm = _norm_newlines(content)
        if args.get("Append") is True and content_norm:
            file_text = _read_workspace_md(payload, path)
            if file_text is not None and file_text.endswith(content_norm):
                cut = len(file_text) - len(content_norm)
                line_start = file_text.rfind("\n", 0, cut) + 1
                prefix = file_text[line_start:cut]
                return [(path, _diff_added(governed.lines(prefix), governed.lines(prefix + content_norm)))]
        return [(path, governed.lines(content_norm))]
    if isinstance(args.get("Edits"), list):
        hunks = [
            (e["Target"], e["Replacement"])
            for e in args["Edits"]
            if isinstance(e, dict) and isinstance(e.get("Target"), str) and isinstance(e.get("Replacement"), str)
        ]
    elif isinstance(args.get("Target"), str) and isinstance(args.get("Replacement"), str):
        hunks = [(args["Target"], args["Replacement"])]
    else:
        return []
    if not hunks:
        return []
    file_text = _read_workspace_md(payload, path)
    found = []
    for target, replacement in hunks:
        found.extend(_expand_partial_edit(target, replacement, file_text))
    return [(path, found)] if found else []
