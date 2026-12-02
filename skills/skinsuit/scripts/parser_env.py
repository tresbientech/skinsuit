"""The private venv of the parser checks: its place, its status and its install.

    python3 parser_env.py install   build the venv (about 1.7 GB on disk)
    python3 parser_env.py status    print missing, installing, failed or ready
    python3 parser_env.py python    print the path of the Python of the venv

This module imports neither spaCy nor NLTK, so every script of the skill can
import it.
"""

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
REQUIREMENTS = HERE / "requirements-parser.txt"
# The families of the parser, each with the fix that a hit prints.
PHRASING = {
    "noun-stack": "Break the stack with a preposition or a clause: the path of the backup file.",
    "dropped-that": "Put the optional that back: the file that I changed, knew that it failed, so that it runs.",
    "inanimate-subject": "Say what the program or person does, in literal words: returns False, not swallows the error; has, not holds.",
    "long-gaps": "Move subjects next to their verbs and split long insertions into their own sentences.",
}
FAMILIES = tuple(PHRASING)
MODEL = "en_core_web_trf"
LOCK_AGE = 3600  # seconds; an older lock belongs to an install that died
RETRY = 24 * 3600  # seconds after a failure before the hooks install again
# torch 2.15 has no wheel for Python 3.10, and 2.14.1 has wheels for 3.10 to 3.14 on every system.
TORCH = "torch==2.14.1"
TORCH_CPU = "https://download.pytorch.org/whl/cpu"
PIP = "26.3"
PIP_ZIPAPP = f"https://bootstrap.pypa.io/pip/zipapp/pip-{PIP}.pyz"
PIP_SHA256 = "be510f6d23d345eeabdd3eec2599a3ca2df3cbc98c4afbe2631561ca12e744d7"
SMOKE = (
    "import nltk, spacy, sys\n"
    "nltk.data.path.insert(0, sys.argv[2])\n"
    "from nltk.corpus import wordnet\n"
    "wordnet.synset('person.n.01')\n"
    "spacy.load(sys.argv[1])('The parser reads this sentence.')\n"
)


def root():
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return pathlib.Path(base) / "skinsuit" / "parser"


def python():
    venv = root() / "venv"
    return venv / "Scripts" / "python.exe" if os.name == "nt" else venv / "bin" / "python"


def nltk_data():
    return root() / "nltk_data"


def in_venv():
    """True when this process runs on the Python of the venv."""
    # The parent folder stays the same under -S, and a resolved executable can be the base Python.
    return pathlib.Path(sys.executable).parent.resolve() == python().parent.resolve()


def spawn(cmd, log):
    """Start cmd apart from the caller, with its output appended to log, and return its Popen at once."""
    # A new session or process group outlives the hook that starts it. On Windows, the child gets a console with no
    # window: under DETACHED_PROCESS, the interpreter that the launcher of a venv starts opens a visible console.
    if os.name == "nt":
        flags = {"creationflags": subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        flags = {"start_new_session": True}
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as out:
        return subprocess.Popen(
            [str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=out, stderr=out, close_fds=True, **flags
        )


def build_id():
    """The hash of what an install builds: torch, the requirements and the model."""
    return hashlib.sha256(TORCH.encode() + REQUIREMENTS.read_bytes() + MODEL.encode()).hexdigest()[:16]


def write_json(path, data):
    # Through a rename, so that a full disk leaves the old file and never half a file.
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def age(path):
    """Seconds since path changed, or None when it does not exist."""
    try:
        return time.time() - path.stat().st_mtime
    except FileNotFoundError:
        return None


def status():
    r = root()
    ready = r / "ready"
    # A new Python or a new version of skinsuit leaves a venv that no longer fits: it installs again.
    if ready.exists() and python().exists() and json.loads(ready.read_text(encoding="utf-8"))["build"] == build_id():
        return "ready"
    lock_age = age(r / "lock")
    if lock_age is not None and lock_age < LOCK_AGE:
        return "installing"
    if (r / "failed").exists():
        return "failed"
    return "missing"


def run(*args):
    # A slow download takes longer than LOCK_AGE in total, so each step renews the lock.
    os.utime(root() / "lock")
    subprocess.run([str(a) for a in args], check=True)


def build():
    venv = root() / "venv"
    shutil.rmtree(venv, ignore_errors=True)
    try:
        run(sys.executable, "-I", "-m", "venv", venv)
    except subprocess.CalledProcessError:
        # Debian and Ubuntu ship venv without ensurepip unless python3-venv is installed.
        shutil.rmtree(venv, ignore_errors=True)
        run(sys.executable, "-I", "-m", "venv", "--without-pip", venv)
        zipapp = root() / f"pip-{PIP}.pyz"
        urllib.request.urlretrieve(PIP_ZIPAPP, zipapp)
        # The install runs only the pip that this file names.
        if hashlib.sha256(zipapp.read_bytes()).hexdigest() != PIP_SHA256:
            raise OSError(f"{PIP_ZIPAPP} does not match its SHA-256")
        run(python(), "-I", zipapp, "install", "--quiet", f"pip=={PIP}")
    else:
        # ensurepip brings the pip of the base Python, and --resume-retries needs pip 25.1 or later.
        run(python(), "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", f"pip=={PIP}")
    # -I keeps the modules of the current folder, a project of the user, out of the build.
    # A timeout resumes the download, so the 450 MB model does not start again from zero.
    # A stalled socket waits 60 s, where the default of pip is 15 s.
    pip = (python(), "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
           "--timeout", "60", "--resume-retries", "5")
    # The default torch wheels of Linux and Windows carry CUDA, about 2 GB more.
    run(*pip, TORCH, *(() if sys.platform == "darwin" else ("--index-url", TORCH_CPU)))
    run(*pip, "-r", REQUIREMENTS)
    run(python(), "-I", "-c", "import nltk, sys; sys.exit(not nltk.download('wordnet', download_dir=sys.argv[1], quiet=True, raise_on_error=True))", nltk_data())
    run(python(), "-I", "-c", SMOKE, MODEL, nltk_data())


def reserve():
    """Take the lock of the install. False when a live install holds it."""
    r = root()
    # NLTK refuses nltk_data when a folder above it is group- or world-writable, as a umask of 002 makes them.
    # mkdir gives its mode to the last folder only, so the umask covers the parents that it creates.
    old = os.umask(0o022)
    try:
        r.mkdir(parents=True, exist_ok=True)
    finally:
        os.umask(old)
    for folder in (r.parent, r):
        folder.chmod(folder.stat().st_mode & ~0o022)
    lock = r / "lock"
    lock_age = age(lock)
    if lock_age is not None and lock_age >= LOCK_AGE:
        lock.unlink(missing_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        return False
    return True


def release():
    (root() / "lock").unlink()


def fail(error):
    write_json(root() / "failed", {"time": time.time(), "error": error, "shown": False})


def break_ready(error):
    """Record that the venv no longer runs, so that the hooks install it again after RETRY."""
    (root() / "ready").unlink(missing_ok=True)
    fail(error)


def due():
    """True when the hooks should start an install: none yet, or a failure older than RETRY."""
    s = status()
    if s == "failed":
        return time.time() - json.loads((root() / "failed").read_text(encoding="utf-8"))["time"] > RETRY
    return s == "missing"


def take_failure():
    """The error of a failed install that no message has shown yet, which it marks as shown."""
    path = root() / "failed"
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["shown"]:
        return None
    write_json(path, {**data, "shown": True})
    return data["error"]


def install(reserved=False):
    """Build the venv once. Exit code 0 when the parser is ready.

    With reserved, the caller holds the lock already: the hooks take it before
    they start this install, so that only one session announces it.
    """
    if status() == "ready":
        if reserved:
            release()
        return 0
    if not reserved and not reserve():
        print(f"skinsuit: another install of the parser is running ({root() / 'lock'})", file=sys.stderr)
        return 1
    try:
        build()
        (root() / "failed").unlink(missing_ok=True)
        write_json(root() / "ready", {"time": time.time(), "model": MODEL, "build": build_id()})
        return 0
    except (subprocess.CalledProcessError, OSError) as e:
        fail(str(e))
        print(f"skinsuit: the install of the parser failed: {e}", file=sys.stderr)
        return 1
    finally:
        release()


def main(argv):
    if argv in (["install"], ["install", "--reserved"]):
        return install(reserved=len(argv) == 2)
    if argv in (["status"], ["python"]):
        print(status() if argv == ["status"] else python())
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
