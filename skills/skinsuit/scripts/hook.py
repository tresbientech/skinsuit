"""The hooks of skinsuit for agent hosts.

hook.py HOST EVENT           read the JSON of the host on stdin, print its JSON
hook.py replay HOST EVENT    the same on the current state, with no write and no parser job,
                             and print the log entry, with the record, to stderr in place of the log;
                             the last payload of each event is in the state folder
hook.py doctor HOST          print what the hooks of HOST did

Events: `session-start` and `subagent-start` print the Digest; `edit` records the lines that an
edit call added to a Markdown file; `reply` checks the reply and those lines,
and stores their hits; `prompt` reads the off switch, then prints the hits.
A hook never breaks the session: an error goes to the log and to a
systemMessage, and the hook exits 0.
"""

import contextlib
import datetime
import json
import os
import pathlib
import re
import shlex
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import antigravity  # noqa: E402
import claude  # noqa: E402
import codex  # noqa: E402
import gemini  # noqa: E402
import markers  # noqa: E402
import config  # noqa: E402
import edits  # noqa: E402
import governed  # noqa: E402
import parser_families  # noqa: E402
import parser_parts  # noqa: E402
import root  # noqa: E402

# The session id becomes a file name, so it must not carry a path.
SESSION_ID = re.compile(r"[A-Za-z0-9-]+")
# The commands that an old install of Gemini CLI wrote into its settings have this path in them.
MARK = "skills/skinsuit/scripts/hook.py"
# Every `command` line of the hook files has the executable in it: skinsuit, or skinsuit.exe on Windows.
EXE_MARK = re.compile(r'[/\\]skinsuit(\.exe)?" hook ')
MAX_AGE = 7 * 24 * 3600
DIGEST = root.SKILL / "digest.md"
# The hosts move a longer additionalContext to a file and show a preview of it.
DIGEST_LIMIT = 10_000
OFF_PHRASES = ("stop skinsuit", "normal mode")
ON_PHRASE = "skinsuit"
STALE = 120  # seconds; a parse job deletes its reply file within seconds of its start
FOUND_LIMIT = 3
FOUND_CHARS = 200
# What the model does with the file hits of a block, by the `files` setting.
ASK = ("Show these hits to the user. In your final reply, ask which they want: fix now, leave it, always fix, "
       "or never ask. Wait for the answer before you edit a file or save a choice. For always fix, run "
       "`{fix}`, then fix the lines. For never ask, run `{remind}`.")
FIX = "Fix these lines in the files, and keep their facts."

HOSTS = {"claude": claude, "codex": codex, "gemini": gemini, "antigravity": antigravity}
# The keys of the record that the read of a host module returns, with the values of a key that it leaves out.
RECORD = {"session": None, "cwd": None, "prompt": None, "turn": None, "turn_guessed": False, "reply": None, "step": None,
          "again": False, "aborted": False, "unattended": False, "subagent": False, "turn_ends": False}


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return pathlib.Path(base) / "skinsuit"


def state_file(host, session):
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session):
        raise ValueError(f"bad session id {session!r}")
    return state_dir() / host / f"{session}.json"


def read_state(path):
    if not path.is_file():
        return {"off": False, "pending": [], "blocked": None}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ValueError(f"corrupt state file {path}") from None


def write_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def clean(host):
    cutoff = time.time() - MAX_AGE
    folder = state_dir() / host
    for path in [*folder.glob("*.json"), *folder.glob("*.payload"), *(folder / "parser").glob("*"), *folder.glob("*.edits/*")]:
        # A parser job, a prompt or a Stop can delete a file after the glob.
        with contextlib.suppress(FileNotFoundError):
            if path.stat().st_mtime < cutoff:
                path.unlink()
    for journal in folder.glob("*.edits"):
        # An edit hook can write into the folder after the check, and rmdir then finds it not empty.
        with contextlib.suppress(OSError):
            if journal.stat().st_mtime < cutoff and not any(journal.iterdir()):
                journal.rmdir()


def digest(settings):
    """The digest files of the settings, then the Digest, whose last sentence is the off switch."""
    text = "\n".join(p.read_text(encoding="utf-8") for p in (*settings["digest"], DIGEST))
    if len(text) > DIGEST_LIMIT:
        raise ValueError(f"the Digest with the digest files of the settings has {len(text)} characters, over {DIGEST_LIMIT}")
    return text


def listing(hits):
    """One line per hit of a reply. The hits of files, which have `at`, come under their family, whose phrasing
    is printed once, since a long file can have many."""
    # A marker list of the project can set the phrasing, so its length is capped.
    lines = [f'  {h["family"]}: "{h["found"]}" -> {h["phrasing"][:200]}' for h in hits if "at" not in h]
    families = {}
    for h in hits:
        if "at" in h:
            families.setdefault((h["family"], h["phrasing"][:200]), []).append(f'    {h["at"]}: "{h["found"]}"')
    for (family, phrasing), places in families.items():
        lines += [f"  {family} -> {phrasing}", *places]
    return "\n".join(lines)


def labelled(hits):
    """The marker hits, each with its family named as `name [lang]`."""
    return [{**h, "family": markers.label(h)} for h in hits]


def prose(text, keep=None):
    """A reply, or the kept lines of a file, as one text for one parse: the limits of long-gaps were measured on whole
    replies."""
    return "\n\n".join(p for p in (governed.prose(section) for _, section in governed.sections(text, keep)) if p)


def findings(found, families):
    """The hits of the families that are on, from the object that the runtime wrote for one text."""
    return [
        {"family": f, "phrasing": parser_families.PHRASING[f], "found": "; ".join(found[f][:FOUND_LIMIT])[:FOUND_CHARS]}
        for f in families if found[f]
    ]


def private(path, data):
    """Write data as JSON that only the owner may read: it has the reply or the lines of a file. A host can send a
    lone surrogate."""
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8", errors="replace") as f:
        json.dump(data, f, ensure_ascii=False)


def start_parse(path, texts, installed):
    """Start the parser runtime, without a wait, on the texts: (at, prose) pairs, with at None for the reply and the
    file name for a file. The labels go next to the texts, since the runtime writes the findings of each text in order."""
    folder = path.parent / "parser"
    folder.mkdir(mode=0o700, exist_ok=True)
    name = f"{path.stem}.{uuid.uuid4().hex}"
    reply, out = folder / f"{name}.reply", folder / f"{name}.found.json"
    private(folder / f"{name}.at.json", [at for at, _ in texts])
    private(reply, [text for _, text in texts])
    parser_parts.spawn(parser_parts.command(installed, reply, out), state_dir() / "parser.log")


def sweep_stale_parser(path, entry):
    """Delete unread parser .reply files older than STALE along with their paired .at.json."""
    folder = path.parent / "parser"
    for reply in folder.glob(f"{path.stem}.*.reply"):
        reply_age = parser_parts.age(reply)
        # A reply that no job took within STALE: the runtime did not start, or died.
        if reply_age is not None and reply_age > STALE:
            reply.unlink(missing_ok=True)
            reply.with_suffix(".at.json").unlink(missing_ok=True)
            entry["stale"] = entry.get("stale", 0) + 1


def discard_journal(folder):
    """Delete edit journal files directly without parsing them."""
    if folder.is_dir():
        for item in folder.glob("*.json"):
            item.unlink(missing_ok=True)


def parsed_hits(path, settings, entry, keep=False):
    """The hits of the finished parser jobs of the session, of the families that are on. It deletes their files and
    the stale ones, unless keep is true."""
    if not keep:
        sweep_stale_parser(path, entry)
    folder = path.parent / "parser"
    hits = []
    for result in sorted(folder.glob(f"{path.stem}.*.found.json")):
        labels = result.with_name(result.name.replace(".found.json", ".at.json"))
        # A job that the version before the parse of files started has no labels, and its one text is a reply.
        ats = json.loads(labels.read_text(encoding="utf-8")) if labels.is_file() else [None]
        for at, found in zip(ats, json.loads(result.read_text(encoding="utf-8")), strict=True):
            if at is None:
                hits += findings(found, settings["parser"])
            else:
                hits += [{**h, "at": at} for h in findings(found, settings["file_parser"])]
        if not keep:
            result.unlink()
            labels.unlink(missing_ok=True)
    return hits


def cli():
    """The command that runs this skinsuit. A frozen skinsuit is its own interpreter."""
    return [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-I", root.SKILL / "scripts" / "skinsuit.py"]


def command_line(host, *args):
    """The command line that runs this skinsuit with args, in the shell where the model of the host runs it."""
    argv = [str(a) for a in (*cli(), *args)]
    if os.name == "nt" and HOSTS[host].POWERSHELL:
        # PowerShell ends a quoted string on any of these four quotes too, and reads a doubled one as one.
        return "& " + " ".join("'" + re.sub("(['‘’‚‛])", r"\1\1", a) + "'" for a in argv)
    return shlex.join(argv)


def block_reason(host, rewrite, advice, files, mode):
    """The reason of a block: the reply hits to rewrite, the other reply hits, and the file hits with what to do."""
    parts = []
    if rewrite:
        parts.append("skinsuit: this reply broke these rules. Rewrite it without them:\n" + listing(rewrite))
    if advice:
        parts.append("skinsuit: this reply broke these rules. Avoid them in your next reply:\n" + listing(advice))
    if files:
        what = FIX if mode == "fix" else ASK.format(
            fix=command_line(host, "settings", "files", "fix"), remind=command_line(host, "settings", "files", "remind"))
        parts.append("skinsuit: the lines that this turn added to files broke these rules:\n" + listing(files) + "\n" + what)
    return "\n\n".join(parts)


def parser_note(settings):
    """Start the fetch of the parser when it is due. The message for the user, or None."""
    if not settings["parser"] or parser_parts.status() == "unreleased":
        return None
    log = state_dir() / "parser.log"
    if parser_parts.due() and parser_parts.reserve():
        previous = parser_parts.take_failure()
        try:
            parser_parts.spawn([*cli(), "parser", "fetch", "--reserved"], log)
        except OSError as e:
            parser_parts.fail(f"the fetch did not start: {e}")
            parser_parts.release()
            return f"skinsuit: the fetch of its parser did not start: {e}"
        note = (f"skinsuit is downloading its parser in the background, into {parser_parts.folder()}. "
                f"Its checks start when the download ends. Log: {log}")
        return note + (f" The last fetch failed: {previous}" if previous else "")
    error = parser_parts.take_failure()
    return f"skinsuit: the fetch of its parser failed: {error}. Log: {log}" if error else None


def on_session_start(host, record, path, state, entry, settings, replay):
    if state["off"]:
        return None
    out = {"context": digest(settings)}
    try:
        note = None if replay else parser_note(settings)
        if note:
            entry["parser"] = parser_parts.status()
    except Exception as e:  # the Digest goes out even when the fetch of the parser cannot start
        entry["parser_error"] = f"{type(e).__name__}: {e}"
        note = f"skinsuit: the fetch of its parser could not start: {e}"
    if note:
        out["note"] = note
    return out


def on_subagent_start(host, record, path, state, entry, settings, replay):
    # The payload has the session of the parent, so its off switch applies to the subagent too.
    return None if state["off"] else {"context": digest(settings)}


def on_edit(host, record, payload, path, state, entry, replay):
    if record["subagent"]:
        entry["subagent"] = True
        return None
    if state["off"]:
        entry["off"] = True
        return None
    entry["edits"] = edits.record(record["cwd"], HOSTS[host].added(payload), None if replay else edits.journal(path))
    return None


def file_hits(path, settings, keep):
    """Every marker hit on the lines that the edits of the turn added, each with its file and line in `at`, and the
    (name, prose) of those lines in each English file, for the parser. With keep, the journal stays.

    A hit counts on the line where it starts. A line counts while its text is one of the added texts of its file.
    Unlike a reply, which the model rewrites whole, a file gets each of its hits listed, so that a fix reaches each line.
    """
    hits, texts = [], []
    scan = {**settings, "families": settings["file_families"]}
    for file, (name, added) in edits.take(edits.journal(path), keep).items():
        # A later call of the turn can move or delete the file.
        if not file.is_file():
            continue
        text = file.read_text(encoding="utf-8", errors="replace")
        keep = {number for number, line in enumerate(governed.lines(text), 1) if line in added}
        language, top, found = markers.scan(text, scan)
        hits += [{**h, "family": markers.label(h), "at": f'{name}:{h["line"]}'}
                 for h in markers.distinct(found, language) if h["line"] in keep]
        lines = prose(text, keep) if top == "en" and settings["file_parser"] else ""
        if lines:
            texts.append((name, lines))
    return hits, texts


def reply_hits(text, settings, entry):
    """The first hit of each family in the reply, those of the families that can block it, and the top score."""
    language, top, found = markers.scan(text, settings)
    hits = labelled(markers.first(markers.distinct(found, language)))
    entry["lang"] = language
    entry["top"] = top
    entry["hits"] = len(hits)
    # A corpus measures the false hits of a family in its own language, so a reply with no detected language only reminds.
    blocking = set() if language is None else {
        i for i, f in enumerate(settings["families"]) if f["action"] == "block" and markers.speaks(f, language)}
    return hits, labelled(markers.first([h for h in found if h["source"] in blocking])), top


def clear_block_keys(state):
    state["blocked"] = None
    state.pop("blocked_input", None)
    state.pop("blocked_step", None)


def reminder(hits):
    """The text of the prompt reminder for the hits of replies and files."""
    replies, files = [h for h in hits if "at" not in h], [h for h in hits if "at" in h]
    parts = []
    if replies:
        parts.append("skinsuit: your last reply broke these rules. Fix them in this reply:\n" + listing(replies))
    if files:
        parts.append("skinsuit: the lines that your last turn added to files broke these rules:\n" + listing(files))
    return "\n\n".join(parts)


def on_reply(host, record, path, state, entry, settings, replay):
    if state["off"]:
        entry["off"] = True
        return None
    note = None
    try:
        files, texts = file_hits(path, settings, replay)
        entry["file_hits"] = len(files)
    except Exception as e:  # a broken journal or file leaves the check of the reply working
        files, texts = [], []
        entry["files_error"] = f"{type(e).__name__}: {e}"
        note = f"skinsuit: the check of the edited files failed: {e}. Log: {state_dir() / 'hook.log'}"
    # The retry of Antigravity after a block can end on the reply that the block was about.
    text = None if record["step"] is not None and record["step"] == state.get("blocked_step") else record["reply"]
    if text is None:
        entry["reply"] = "missing"
        hits, blocked, top = [], [], None
    else:
        hits, blocked, top = reply_hits(text, settings, entry)
    rewrite = settings["gate"] == "block" and blocked
    ask = settings["files"] != "remind" and files
    mode = "fix" if settings["files"] == "ask" and record["unattended"] else settings["files"]
    # After a block, the host sets the again flag on the next Stop, which then only reminds. That Stop comes before
    # any prompt, so pending keeps the hits that the reason leaves out.
    block = (rewrite or ask) and not record["again"] and state.get("blocked") is None
    reason = None
    if block:
        entry["block"] = len(blocked) if rewrite else 0
        entry["file_block"] = len(files) if ask else 0
        # A reply that is not rewritten stays in front of the user, so its hits are advice for the next reply.
        reason = block_reason(host, blocked if rewrite else [], [] if rewrite else hits, files if ask else [], mode)
        state["pending"] += [] if ask else files
        state["blocked"], state["blocked_step"], state["blocked_input"] = reason, record["step"], record["prompt"]
    else:
        state["pending"] += hits + files
        if record["turn_ends"]:
            clear_block_keys(state)
    out = {"block": reason, "note": note}
    if replay:
        return out
    # The parse of a reply that stays in front of the user, and of the added lines of files, adds its hits to the
    # next prompt.
    reply = prose(text) if top == "en" and settings["parser"] and not (block and rewrite) else ""
    texts = ([(None, reply)] if reply else []) + texts
    installed = parser_parts.parts() if texts else None
    if installed:
        try:
            start_parse(path, texts, installed)
            entry["parse"] = len(texts)
        except OSError as e:  # the regex hits are saved above; the parse skips this turn
            entry["parse_error"] = f"{type(e).__name__}: {e}"
    return out


def on_prompt(host, record, path, state, entry, settings, replay):
    prompt = record["prompt"]
    # Gemini CLI sends the reason of a block as the prompt of its retry, which stays in the turn of the block.
    if prompt != state.get("blocked"):
        clear_block_keys(state)
    command = prompt.strip().casefold()
    if command in OFF_PHRASES or command == ON_PHRASE:
        state["off"] = command != ON_PHRASE
        state["pending"] = []
        if not replay:
            parsed_hits(path, settings, entry)
            # The edits of a turn that ended without a Stop.
            edits.take(edits.journal(path))
        entry["off"] = state["off"]
        return None if state["off"] else {"context": digest(settings)}
    if state["off"]:
        return None
    hits = state["pending"] + parsed_hits(path, settings, entry, keep=replay)
    entry["hits"] = len(hits)
    state["pending"] = []
    return {"context": reminder(hits)} if hits else None


def on_abort(path, state, replay):
    """A Stop that the user or an error ended: its edits and its block go, and nothing is checked."""
    if not replay:
        discard_journal(edits.journal(path))
    clear_block_keys(state)


EVENTS = {"session-start": on_session_start, "subagent-start": on_subagent_start, "reply": on_reply, "prompt": on_prompt}


def write_payload(host, event, raw):
    """Save the last payload of host and event atomically with owner-only permissions."""
    # replay reads the last payload of each host and event from this file.
    # The payload has the prompt or the reply, so only the owner may read it.
    (state_dir() / host).mkdir(parents=True, exist_ok=True, mode=0o700)
    # Parallel edit calls run their hooks at once, so each one writes its own file and renames it.
    last = state_dir() / host / f"last-{event}.payload"
    temp = last.with_name(f".{uuid.uuid4().hex}.payload")
    with os.fdopen(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(raw)
    os.replace(temp, last)


def repeated(record, state):
    """True for a prompt event in the middle of a turn, or for the continuation after a block."""
    if record["turn"] is not None and record["turn"] == state.get("turn"):
        return True
    return record["turn_guessed"] and state.get("blocked") is not None and record["prompt"] == state.get("blocked_input")


def run(host, event, raw, replay=False):
    entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "host": host, "event": event}
    saved = replay
    try:
        payload = json.loads(raw.decode("utf-8"))
        entry["keys"] = sorted(payload)
        found = HOSTS[host].read(event, payload, entry)
        if found.keys() - RECORD.keys():
            raise ValueError(f"the record of {host} has the keys {sorted(found.keys() - RECORD.keys())}")
        record = {**RECORD, **found}
        if replay:
            entry["record"] = {k: v for k, v in record.items() if k != "reply"}
        path = state_file(host, record["session"])
        # A host can send a prompt event at each step of a turn, and such a call leaves no trace.
        if event == "prompt" and repeated(record, read_state(path)):
            entry["skipped"] = True
            return HOSTS[host].write(event, None), entry
        if not replay:
            saved = True
            write_payload(host, event, raw)
            clean(host)
        state = read_state(path)
        before = json.dumps(state, sort_keys=True)
        if replay and event == "reply":
            # A replay judges a Stop as the first Stop of its turn.
            clear_block_keys(state)
            record["again"] = False
        if record["turn"] is not None:
            # The turn goes into the state before the load of the settings, so that the later calls of the turn skip
            # even when the settings fail to load.
            state["turn"] = record["turn"]
        try:
            if event == "edit":
                # An edit needs no settings, and their load takes about 20 ms, at every edit call.
                out = on_edit(host, record, payload, path, state, entry, replay)
            elif event == "reply" and record["aborted"]:
                out = on_abort(path, state, replay)
            else:
                settings = config.load(record["cwd"])
                out = EVENTS[event](host, record, path, state, entry, settings, replay)
        finally:
            # A handler that fails keeps what it changed before the error. A reply or a prompt of a session that is on
            # refreshes the state file, so that clean keeps it and doctor lists it as the newest.
            changed = json.dumps(state, sort_keys=True) != before
            if not replay and (changed or event in ("reply", "prompt") and not state["off"]):
                write_state(path, state)
    except Exception as e:  # the session goes on; the log and the message carry the error
        entry["error"] = f"{type(e).__name__}: {e}"
        out = {"note": f"skinsuit hook error: {e}. Log: {state_dir() / 'hook.log'}"}
        if not saved:
            # A payload that failed before its save stays for replay. An error of the save leaves the first error.
            with contextlib.suppress(OSError):
                write_payload(host, event, raw)
    out = HOSTS[host].write(event, out)
    if not replay:
        state_dir().mkdir(parents=True, exist_ok=True)
        with open(state_dir() / "hook.log", "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
    return out, entry


def doctor(host):
    print(f"executable: {sys.executable}")
    print(f"state folder: {state_dir()}")
    mod = HOSTS[host]
    path = mod.WIRING
    try:
        hooks = mod.declared(path) if path.is_file() else {}
    except ValueError:
        print(f"{path} is not plain JSON, so doctor cannot read its hooks")
        hooks = {}
    except KeyError as e:
        print(f"{path} has no key {e}, so doctor cannot read its hooks")
        hooks = {}
    for event in mod.EVENTS.values():
        commands = hooks.get(event, [])
        print(f"{event}: {'declared' if any(EXE_MARK.search(c) for c in commands) else 'MISSING'} in {path}")
    log = state_dir() / "hook.log"
    lines = [l for l in log.read_text(encoding="utf-8").splitlines() if json.loads(l)["host"] == host] if log.is_file() else []
    print(f"last log lines ({len(lines)} for {host}):")
    for line in lines[-5:]:
        print(f"  {line}")
    print(f"parser: {parser_parts.status()} in {parser_parts.folder()}")
    states = sorted((state_dir() / host).glob("*.json"), key=lambda p: p.stat().st_mtime)
    print(f"newest state: {states[-1].name} {states[-1].read_text(encoding='utf-8')}" if states else "newest state: none")
    for last in sorted((state_dir() / host).glob("last-*.payload")):
        print(f"last payload: {last}")


def main(argv):
    if len(argv) == 2 and argv[0] == "doctor" and argv[1] in HOSTS:
        doctor(argv[1])
        return 0
    replay = argv[:1] == ["replay"]
    args = argv[1:] if replay else argv
    if len(args) != 2 or args[0] not in HOSTS or args[1] not in HOSTS[args[0]].EVENTS:
        print(__doc__, file=sys.stderr)
        return 2
    out, entry = run(args[0], args[1], sys.stdin.buffer.read(), replay=replay)
    if out is not None:
        sys.stdout.buffer.write(json.dumps(out).encode("utf-8"))
    if replay:
        print(json.dumps(entry), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
