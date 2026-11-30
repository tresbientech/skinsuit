"""Wire skinsuit into a host that no plugin manifest can wire.

install.py codex|gemini             add the hooks of skinsuit to the settings of the host
install.py codex|gemini --remove    take them out again

The first install keeps the original bytes of the file. --remove puts them back
when nobody changed the file since; otherwise it removes only the hooks of
skinsuit.
"""

import base64
import hashlib
import json
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "skinsuit" / "scripts"))
import hook  # noqa: E402

HOOK = ROOT / "skills" / "skinsuit" / "scripts" / "hook.py"
TIMEOUT = {"codex": 10, "gemini": 10_000}  # seconds for Codex, milliseconds for Gemini
NOTES = {
    "codex": "Codex runs a new hook only after you review and trust it: open Codex and accept the hooks of skinsuit.",
    "gemini": "Install the extension for the Digest: gemini extensions install https://github.com/tresbientech/skinsuit",
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def parse(raw, path, snippet):
    if raw is None:
        return {}
    try:
        return json.loads(raw)
    except ValueError:
        # The settings of Gemini CLI may have comments, which this script cannot keep.
        sys.exit(f"{path} is not plain JSON, so it stays as it is. Add these hooks by hand:\n{snippet}")


def strip(data):
    """The settings without the hooks of skinsuit."""
    hooks = data.get("hooks", {})
    for event in list(hooks):
        groups = [{**g, "hooks": [h for h in g["hooks"] if hook.MARK not in h.get("command", "")]} for g in hooks[event]]
        hooks[event] = [g for g in groups if g["hooks"]]
        if not hooks[event]:
            del hooks[event]
    if data.get("hooks") == {}:
        del data["hooks"]
    return data


def ours(host):
    python, script = pathlib.Path(sys.executable).as_posix(), HOOK.as_posix()
    return {event: [{"hooks": [{"type": "command", "command": f'"{python}" "{script}" {host} {key}', "timeout": TIMEOUT[host]}]}]
            for key, event in hook.HOSTS[host]["events"].items()}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".skinsuit-tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def main(argv):
    if len(argv) not in (1, 2) or argv[0] not in TIMEOUT or argv[1:] not in ([], ["--remove"]):
        print(__doc__, file=sys.stderr)
        return 2
    host, remove = argv[0], argv[1:] == ["--remove"]
    path = hook.wiring(host).resolve()
    record = hook.state_dir() / "install" / f"{digest(str(path).encode())[:16]}.json"
    raw = path.read_bytes() if path.is_file() else None
    snippet = json.dumps({"hooks": ours(host)}, indent=2)
    current = parse(raw, path, snippet)
    saved = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else None

    if remove:
        if saved and raw is not None and digest(raw) == saved["written"]:
            if saved["original"] is None:
                path.unlink()
            else:
                write(path, base64.b64decode(saved["original"]))
        elif raw is not None and strip(json.loads(raw)) != current:
            write(path, (json.dumps(strip(current), indent=2) + "\n").encode("utf-8"))
        record.unlink(missing_ok=True)
        print(f"removed the hooks of skinsuit from {path}")
        return 0

    wanted = strip(json.loads(raw)) if raw is not None else {}
    for event, groups in ours(host).items():
        wanted.setdefault("hooks", {}).setdefault(event, []).extend(groups)
    if wanted == current:
        print(f"{path} already has the hooks of skinsuit")
        return 0
    text = (json.dumps(wanted, indent=2) + "\n").encode("utf-8")
    saved = saved or {"path": str(path), "original": base64.b64encode(raw).decode() if raw is not None else None}
    record.parent.mkdir(parents=True, exist_ok=True)
    record.write_text(json.dumps({**saved, "written": digest(text)}), encoding="utf-8")
    write(path, text)
    print(f"wrote the hooks of skinsuit to {path}\n{NOTES[host]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
