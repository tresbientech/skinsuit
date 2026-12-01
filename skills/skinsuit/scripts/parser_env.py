"""The private venv of the parser checks: its place, its status and its install.

    python3 parser_env.py install   build the venv (about 1.3 GB)
    python3 parser_env.py status    print missing, installing, failed or ready
    python3 parser_env.py python    print the path of the Python of the venv

This module imports neither spaCy nor NLTK, so every script of the skill can
import it.
"""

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
FAMILIES = ("noun-stack", "dropped-that", "inanimate-subject", "long-gaps")
MODEL = "en_core_web_trf"
LOCK_AGE = 3600  # seconds; an older lock belongs to an install that died
TORCH_CPU = "https://download.pytorch.org/whl/cpu"
GET_PIP = "https://bootstrap.pypa.io/get-pip.py"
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
    # A new session or process group outlives the hook that starts it.
    if os.name == "nt":
        flags = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
    else:
        flags = {"start_new_session": True}
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as out:
        return subprocess.Popen(
            [str(c) for c in cmd], stdin=subprocess.DEVNULL, stdout=out, stderr=out, close_fds=True, **flags
        )


def status():
    r = root()
    lock = r / "lock"
    if (r / "ready").exists():
        return "ready"
    if lock.exists() and time.time() - lock.stat().st_mtime < LOCK_AGE:
        return "installing"
    if (r / "failed").exists():
        return "failed"
    return "missing"


def run(*args):
    subprocess.run([str(a) for a in args], check=True)


def build():
    venv = root() / "venv"
    shutil.rmtree(venv, ignore_errors=True)
    try:
        run(sys.executable, "-m", "venv", venv)
    except subprocess.CalledProcessError:
        # Debian and Ubuntu ship venv without ensurepip unless python3-venv is installed.
        shutil.rmtree(venv, ignore_errors=True)
        run(sys.executable, "-m", "venv", "--without-pip", venv)
        script = root() / "get-pip.py"
        urllib.request.urlretrieve(GET_PIP, script)
        run(python(), script, "--quiet")
    pip = (python(), "-m", "pip", "install", "--quiet", "--disable-pip-version-check")
    # The default torch wheels of Linux and Windows carry CUDA, about 2 GB more.
    run(*pip, "torch", *(() if sys.platform == "darwin" else ("--index-url", TORCH_CPU)))
    run(*pip, "-r", REQUIREMENTS)
    run(python(), "-m", "spacy", "download", MODEL)
    run(python(), "-c", "import nltk, sys; sys.exit(not nltk.download('wordnet', download_dir=sys.argv[1], quiet=True, raise_on_error=True))", nltk_data())
    run(python(), "-c", SMOKE, MODEL, nltk_data())


def install():
    """Build the venv once. Exit code 0 when the parser is ready."""
    r = root()
    if status() == "ready":
        return 0
    r.mkdir(parents=True, exist_ok=True)
    lock = r / "lock"
    if lock.exists() and time.time() - lock.stat().st_mtime >= LOCK_AGE:
        lock.unlink()
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
    except FileExistsError:
        print(f"skinsuit: another install of the parser is running ({lock})", file=sys.stderr)
        return 1
    try:
        build()
        (r / "failed").unlink(missing_ok=True)
        (r / "ready").write_text(json.dumps({"time": time.time(), "model": MODEL}), encoding="utf-8")
        return 0
    except (subprocess.CalledProcessError, OSError) as e:
        (r / "failed").write_text(json.dumps({"time": time.time(), "error": str(e)}), encoding="utf-8")
        print(f"skinsuit: the install of the parser failed: {e}", file=sys.stderr)
        return 1
    finally:
        lock.unlink()


def main(argv):
    if argv == ["install"]:
        return install()
    if argv in (["status"], ["python"]):
        print(status() if argv == ["status"] else python())
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
