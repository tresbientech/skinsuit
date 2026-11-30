"""The hooks of skinsuit for agent hosts.

hook.py HOST EVENT           read the JSON of the host on stdin, print its JSON
hook.py replay HOST EVENT    the same, and print the log entry to stderr
hook.py doctor HOST          print what the hooks of HOST did

Events: `reply` checks the reply and stores its hits; `prompt` prints them.
A hook never breaks the session: an error goes to the log and to a
systemMessage, and the hook exits 0.
"""

import datetime
import json
import os
import pathlib
import platform
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bans  # noqa: E402

PLUGIN_ROOT = HERE.parents[2]
# The session id becomes a file name, so it must not carry a path.
SESSION_ID = re.compile(r"[A-Za-z0-9-]+")
MAX_AGE = 7 * 24 * 3600

HOSTS = {
    "claude": {
        "reply": "last_assistant_message",
        "events": {"reply": "Stop", "prompt": "UserPromptSubmit"},
        "wiring": PLUGIN_ROOT / "hooks" / "hooks.json",
    },
}


def state_dir():
    base = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return pathlib.Path(base) / "skinsuit"


def state_file(host, session):
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session):
        raise ValueError(f"bad session id {session!r}")
    return state_dir() / host / f"{session}.json"


def read_state(path):
    if not path.is_file():
        return {"off": False, "pending": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        raise ValueError(f"corrupt state file {path}") from None


def write_state(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state), encoding="utf-8")


def clean(host):
    cutoff = time.time() - MAX_AGE
    for path in (state_dir() / host).glob("*.json"):
        if path.stat().st_mtime < cutoff:
            path.unlink()


def on_reply(host, payload, path, entry):
    text = payload.get(HOSTS[host]["reply"])
    if text is None:
        entry["reply"] = "missing"
        return None
    hits = bans.check(text, bans.load(bans.BANS_FILE))
    entry["hits"] = len(hits)
    state = read_state(path)
    state["pending"] = hits
    write_state(path, state)
    return None


def on_prompt(host, payload, path, entry):
    state = read_state(path)
    hits = state["pending"]
    entry["hits"] = len(hits)
    if not hits:
        return None
    state["pending"] = []
    write_state(path, state)
    lines = [f'  {h["family"]}: "{h["found"]}" -> {h["phrasing"]}' for h in hits]
    text = "skinsuit: your last reply broke these rules. Fix them in this reply:\n" + "\n".join(lines)
    return {"hookSpecificOutput": {"hookEventName": HOSTS[host]["events"]["prompt"], "additionalContext": text}}


EVENTS = {"reply": on_reply, "prompt": on_prompt}


def run(host, event, raw):
    entry = {"time": datetime.datetime.now().isoformat(timespec="seconds"), "host": host, "event": event}
    try:
        payload = json.loads(raw)
        entry["keys"] = sorted(payload)
        clean(host)
        out = EVENTS[event](host, payload, state_file(host, payload.get("session_id")), entry)
    except Exception as e:  # the session goes on; the log and the message carry the error
        entry["error"] = f"{type(e).__name__}: {e}"
        out = {"systemMessage": f"skinsuit hook error: {e}. Log: {state_dir() / 'hook.log'}"}
    state_dir().mkdir(parents=True, exist_ok=True)
    with open(state_dir() / "hook.log", "a", encoding="utf-8") as log:
        log.write(json.dumps(entry) + "\n")
    return out, entry


def doctor(host):
    print(f"python: {platform.python_version()} ({sys.executable})")
    print(f"state folder: {state_dir()}")
    wiring = HOSTS[host]["wiring"]
    declared = set(json.loads(wiring.read_text(encoding="utf-8"))["hooks"]) if wiring.is_file() else set()
    for event in HOSTS[host]["events"].values():
        print(f"{event}: {'declared' if event in declared else 'MISSING'} in {wiring}")
    log = state_dir() / "hook.log"
    lines = [l for l in log.read_text(encoding="utf-8").splitlines() if json.loads(l)["host"] == host] if log.is_file() else []
    print(f"last log lines ({len(lines)} for {host}):")
    for line in lines[-5:]:
        print(f"  {line}")
    states = sorted((state_dir() / host).glob("*.json"), key=lambda p: p.stat().st_mtime)
    print(f"newest state: {states[-1].name} {states[-1].read_text(encoding='utf-8')}" if states else "newest state: none")


def main(argv):
    if len(argv) == 2 and argv[0] == "doctor" and argv[1] in HOSTS:
        doctor(argv[1])
        return 0
    replay = argv[:1] == ["replay"]
    args = argv[1:] if replay else argv
    if len(args) != 2 or args[0] not in HOSTS or args[1] not in EVENTS:
        print(__doc__, file=sys.stderr)
        return 2
    out, entry = run(args[0], args[1], sys.stdin.buffer.read().decode("utf-8"))
    if out:
        sys.stdout.buffer.write(json.dumps(out).encode("utf-8"))
    if replay:
        print(json.dumps(entry), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
