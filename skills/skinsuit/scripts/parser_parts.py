"""The parts of the parser, a frozen runtime and a model folder: where they are, and how they are fetched.

skinsuit parser fetch [--reserved]   download the parts that parser.json names and that are not installed

<data>/parser/installed.json is {"runtime": ID, "model": ID}. The runtime is at
<data>/parser/runtime/<ID>/skinsuit-parser and the model at <data>/parser/model/<ID>/.
The release file, parser.json next to digest.md, has the parts of one version:
{"version": V, "model": ENTRY, "runtime": {TARGET: ENTRY}}, and an ENTRY is {"id": HEX, "url": URL, "sha256": HEX}.
The SHA-256 is the digest of a .tar.gz whose entries are relative to the folder of the part.
Standard library only.
"""

import functools
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import uuid

# Every hook imports this module, so the modules of the network and of the archives load in the
# functions that download, where they cost no hook its start.

# Under python -I, the directory of this script is not on the import path.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import root  # noqa: E402

RELEASE = root.SKILL / "parser.json"
ID = re.compile(r"[0-9a-f]+")
LOCK_AGE = 3600  # seconds; an older lock belongs to a fetch that died
RETRY = 24 * 3600  # seconds after a failure before the hooks fetch again
CHUNK = 1 << 20
TIMEOUT = 60  # seconds that a stalled socket waits
RENAME_TRIES = 10
# The Linux build comes from almalinux:8, whose libssl looks for its CA bundle in /etc/pki/tls, which Debian and
# Ubuntu lack. The first of these that exists is the bundle of the system then.
CA_FILES = (
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
    "/etc/ssl/ca-bundle.pem",
    "/etc/ssl/cert.pem",
)


def folder():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return pathlib.Path(base) / "skinsuit" / "parser"


def target():
    """The name of the folder under executables/ that holds the build of this system."""
    return "Windows_NT-x86_64" if os.name == "nt" else f"{os.uname().sysname}-{os.uname().machine}"


def runtime_exe(id):
    return folder() / "runtime" / id / ("skinsuit-parser.exe" if os.name == "nt" else "skinsuit-parser")


def parts():
    """(runtime executable, model folder), or None when no parts are installed."""
    installed = folder() / "installed.json"
    if not installed.is_file():
        return None
    ids = json.loads(installed.read_text(encoding="utf-8"))
    # The ID becomes a path, and a person can edit the file.
    for name in ("runtime", "model"):
        if not ID.fullmatch(ids[name]):
            raise ValueError(f"{installed}: {name} is not lowercase hex: {ids[name]!r}")
    return runtime_exe(ids["runtime"]), folder() / "model" / ids["model"]


def command(installed, src, out):
    """The command that parses the JSON list of texts in src and writes the findings to out."""
    runtime, model = installed
    return [runtime, root.SKILL / "scripts", model, src, out]


def wanted():
    """{"model": ENTRY, "runtime": ENTRY}, with the runtime None when the release file has none for this system."""
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    entries = {"model": release["model"], "runtime": release["runtime"].get(target())}
    for name, entry in entries.items():
        # The ID becomes a path, and the release file comes from the network.
        if entry and not ID.fullmatch(entry["id"]):
            raise ValueError(f"{RELEASE}: the {name} id is not lowercase hex: {entry['id']!r}")
    return entries


def wanted_ids():
    return {name: entry and entry["id"] for name, entry in wanted().items()}


def spawn(cmd, log):
    """Start cmd apart from the caller, with its output appended to log, and return its Popen at once."""
    # A new session or process group outlives the hook that starts it. On Windows, CREATE_NO_WINDOW gives the child
    # a console with no window: under DETACHED_PROCESS, a child that needs a console opens a visible one.
    if os.name == "nt":
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        flags = {"start_new_session": True}
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as out:
        return subprocess.Popen(
            [str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=out, stderr=out, close_fds=True, **flags
        )


def replace(src, dst):
    """os.replace, tried again for a few seconds: Windows Defender holds the files that a download just wrote."""
    for attempt in range(RENAME_TRIES):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if attempt == RENAME_TRIES - 1:
                raise
            time.sleep(0.5)


def write_json(path, data):
    # Through a rename, so that a full disk leaves the old file and never half a file.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    replace(tmp, path)


def age(path):
    """Seconds since path changed, or None when it does not exist."""
    try:
        return time.time() - path.stat().st_mtime
    except FileNotFoundError:
        return None


def status():
    """unreleased, missing, installing, failed or ready: the state of the parts that the release file names."""
    if not RELEASE.is_file():
        return "unreleased"
    r = folder()
    ids = wanted_ids()
    installed = r / "installed.json"
    if installed.is_file() and json.loads(installed.read_text(encoding="utf-8")) == ids and runtime_exe(ids["runtime"]).exists():
        return "ready"
    lock_age = age(r / "fetch.lock")
    if lock_age is not None and lock_age < LOCK_AGE:
        return "installing"
    failed = r / "fetch.failed"
    if failed.exists() and json.loads(failed.read_text(encoding="utf-8"))["ids"] == ids:
        return "failed"
    return "missing"


def due():
    """True when the hooks should start a fetch: no parts of this release yet, or a failure older than RETRY."""
    s = status()
    if s == "failed":
        return time.time() - json.loads((folder() / "fetch.failed").read_text(encoding="utf-8"))["time"] > RETRY
    return s == "missing"


def reserve():
    """Take the lock of the fetch. False when a live fetch holds it."""
    r = folder()
    # Downloaded code must not be writable by the group or by others, as a umask of 002 would make it.
    # mkdir gives its mode to the last folder only, so the umask covers the parents that it creates.
    old = os.umask(0o022)
    try:
        r.mkdir(parents=True, exist_ok=True)
    finally:
        os.umask(old)
    for path in (r.parent, r):
        path.chmod(path.stat().st_mode & ~0o022)
    lock = r / "fetch.lock"
    lock_age = age(lock)
    if lock_age is not None and lock_age >= LOCK_AGE:
        lock.unlink(missing_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def release():
    (folder() / "fetch.lock").unlink()


def fail(error):
    write_json(folder() / "fetch.failed", {"time": time.time(), "error": error, "shown": False, "ids": wanted_ids()})


def take_failure():
    """The error of a failed fetch that no message has shown yet, which it marks as shown."""
    path = folder() / "fetch.failed"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["shown"]:
        return None
    write_json(path, {**data, "shown": True})
    return data["error"]


@functools.cache
def tls():
    import ssl
    context = ssl.create_default_context()
    paths = ssl.get_default_verify_paths()
    if os.name != "nt" and not (paths.cafile or paths.capath):
        for name in CA_FILES:
            if os.path.isfile(name):
                context.load_verify_locations(name)
                break
        else:
            raise OSError("no CA bundle of the system: none of " + ", ".join(CA_FILES) + " exists")
    return context


def download(url, path):
    """Write the body of url to path and return its SHA-256. Each chunk renews the lock."""
    import urllib.parse
    import urllib.request
    lock = folder() / "fetch.lock"
    digest = hashlib.sha256()
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT, context=tls()) as response:
            if urllib.parse.urlsplit(response.geturl()).scheme != urllib.parse.urlsplit(url).scheme:
                raise OSError(f"redirects to {response.geturl()}, which changes the scheme")
            with open(path, "wb") as out:
                while chunk := response.read(CHUNK):
                    out.write(chunk)
                    digest.update(chunk)
                    # A slow download takes longer than LOCK_AGE in total.
                    os.utime(lock)
    except OSError as e:
        raise OSError(f"{url}: {e}") from e
    return digest.hexdigest()


def extract(archive, dest):
    import tarfile
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        for member in members:
            # Raw names, on every system: the archive may come from a Windows build, and the "data" filter of
            # tarfile does not look at drive letters or at a backslash.
            if re.match(r"[/\\]|[A-Za-z]:", member.name) or ".." in re.split(r"[/\\]", member.name):
                raise ValueError(f"{archive.name} has an entry outside its folder: {member.name!r}")
        tar.extractall(dest, members=members, filter="data")


def get(kind, entry):
    """Download, check and unpack one part into <kind>/<id>."""
    staging = folder() / "staging" / uuid.uuid4().hex
    staging.mkdir(parents=True)
    archive = staging / "part.tar.gz"
    try:
        if download(entry["url"], archive) != entry["sha256"]:
            raise OSError(f"{entry['url']} does not match its SHA-256")
        extract(archive, staging / "part")
        (folder() / kind).mkdir(exist_ok=True)
        replace(staging / "part", folder() / kind / entry["id"])
    except BaseException:
        # A part that fails a check is deleted, and a failed deletion is an error.
        shutil.rmtree(staging)
        raise
    # Best effort: on Windows, Defender may still hold a file in it.
    shutil.rmtree(staging, ignore_errors=True)


def retire():
    """Delete what the venv era left."""
    r = folder()
    for name in ("venv", "nltk_data"):
        shutil.rmtree(r / name, ignore_errors=True)
    for name in ("ready", "failed", "lock"):
        (r / name).unlink(missing_ok=True)
    for pyz in r.glob("pip-*.pyz"):
        pyz.unlink()


def prune(want):
    """Delete the runtime and model folders that neither installed.json nor the release file names."""
    installed = folder() / "installed.json"
    keep = json.loads(installed.read_text(encoding="utf-8")) if installed.is_file() else {}
    for kind in ("runtime", "model"):
        for old in (folder() / kind).glob("*"):
            # An earlier fetch replaced it, so no parse runs from it. Windows may still hold a file in it: the next
            # fetch tries again.
            if old.name not in (keep.get(kind), want[kind]["id"]):
                shutil.rmtree(old, ignore_errors=True)


def fetch(reserved=False):
    """Fetch the parts of the release file once. Exit code 0 when the parser is ready.

    With reserved, the caller holds the lock already: the hooks take it before
    they start this fetch, so that only one session announces it.
    """
    import http.client
    import tarfile
    held, want = reserved, None
    # Downloaded code must not be writable by the group or by others: the folders that the fetch and tarfile create
    # take the umask of the caller, and a umask of 002 would open them.
    old_umask = os.umask(0o022)
    try:
        want = wanted()
        if status() == "ready":
            return 0
        if not reserved:
            held = reserve()
            if not held:
                print(f"skinsuit: another fetch of the parser is running ({folder() / 'fetch.lock'})", file=sys.stderr)
                return 1
        if want["runtime"] is None:
            raise ValueError(f"{RELEASE} has no parser runtime for {target()}")
        # The lock is held: no other fetch uses a staging folder.
        shutil.rmtree(folder() / "staging", ignore_errors=True)
        prune(want)
        for kind in ("runtime", "model"):
            entry = want[kind]
            part = folder() / kind / entry["id"]
            if kind == "runtime" and part.exists() and not runtime_exe(entry["id"]).exists():
                shutil.rmtree(part)
            if not part.exists():
                get(kind, entry)
        write_json(folder() / "installed.json", {name: entry["id"] for name, entry in want.items()})
        (folder() / "fetch.failed").unlink(missing_ok=True)
        retire()
        return 0
    except (OSError, http.client.HTTPException, ValueError, KeyError, tarfile.TarError) as e:
        print(f"skinsuit: the fetch of the parser failed: {e}", file=sys.stderr)
        # Without a readable release file, a failure has no ids to record.
        if want:
            fail(str(e))
        return 1
    finally:
        os.umask(old_umask)
        if held:
            release()


def main(argv):
    if argv in (["fetch"], ["fetch", "--reserved"]):
        return fetch(reserved=len(argv) == 2)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
