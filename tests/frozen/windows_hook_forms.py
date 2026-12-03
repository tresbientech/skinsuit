"""Runs the candidate hook commands of Claude Code on Windows under each shell and prints a Markdown table.

SKINSUIT_EXE=<path>\\skinsuit.exe SKINSUIT_TREE=<plugin root> python tests/frozen/windows_hook_forms.py

It is a probe, not a test: it exits 0 whatever the table says, and the table decides the hook command of the
manifest. The plugin root is a copy of the tree at a path with a space. The event JSON goes in as UTF-8 bytes and
stdin is then closed, as Claude Code does.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_frozen as frozen  # noqa: E402

GIT_BASH = r"C:\Program Files\Git\bin\bash.exe"
TARGET = frozen.EXE.parent.name
# The hook line of the manifest, and the same line for the other candidates.
TODAY = json.loads((frozen.TREE / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["hooks"]["UserPromptSubmit"][0]["hooks"][0]["command"]
FORWARD = '& "${CLAUDE_PLUGIN_ROOT}/executables/Windows_NT-x86_64/skinsuit.exe" hook claude prompt'
SEED = json.dumps({**frozen.CLAUDE_STOP, "cwd": str(frozen.TREE)}).encode("utf-8")
PROMPT = json.dumps({**frozen.CLAUDE_PROMPT, "cwd": str(frozen.TREE)}).encode("utf-8")


def powershell(line):
    # Claude Code rewrites the placeholder for PowerShell to the variable of its own environment.
    return ["pwsh", "-NoProfile", "-Command", line.replace("${CLAUDE_PLUGIN_ROOT}", "${env:CLAUDE_PLUGIN_ROOT}")]


def candidates(root):
    exe = str(root / "executables" / TARGET / "skinsuit.exe")
    return [
        ("a. today's line", {"Git Bash": [GIT_BASH, "-c", TODAY], "PowerShell": powershell(TODAY)}),
        ("b. `& \"${CLAUDE_PLUGIN_ROOT}/...\"`", {"Git Bash": [GIT_BASH, "-c", FORWARD], "PowerShell": powershell(FORWARD)}),
        ("c. exec form, literal path", {"direct": [exe, "hook", "claude", "prompt"]}),
    ]


def run(argv, root, stdin):
    state = pathlib.Path(tempfile.mkdtemp())
    env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(root), "XDG_STATE_HOME": str(state / "state"),
           "XDG_CONFIG_HOME": str(state / "config"), "XDG_DATA_HOME": str(state / "data")}
    (state / "data" / "skinsuit" / "parser").mkdir(parents=True)
    (state / "data" / "skinsuit" / "parser" / "fetch.lock").touch()  # a fresh lock stands for a running fetch
    seed = subprocess.run([str(frozen.EXE), "hook", "claude", "reply"], input=SEED, capture_output=True, env=env, cwd=frozen.TREE)
    assert seed.returncode == 0, seed.stderr
    try:
        result = subprocess.run(argv, input=stdin, capture_output=True, env=env, cwd=frozen.TREE, timeout=60)
    finally:
        shutil.rmtree(state, ignore_errors=True)
    return result


def cell(result):
    try:
        out = json.loads(result.stdout)
        expected = "copula-substitute" in json.dumps(out)
    except ValueError:
        expected = False
    return f"exit {result.returncode}, {'expected JSON' if expected else 'no expected JSON'}"


def main():
    work = pathlib.Path(tempfile.mkdtemp()) / "a folder"
    shutil.copytree(frozen.TREE, work, symlinks=True)
    rows = ["| Candidate | Git Bash | PowerShell | direct |", "|---|---|---|---|"]
    for name, shells in candidates(work):
        rows.append(f"| {name} | " + " | ".join(cell(run(shells[s], work, PROMPT)) if s in shells else "n/a" for s in ("Git Bash", "PowerShell", "direct")) + " |")
    exe = str(work / "executables" / TARGET / "skinsuit.exe")
    # A native program that exits 2 under `pwsh -Command`: the code that Claude Code reads as a block.
    two = subprocess.run(["pwsh", "-NoProfile", "-Command", f'& "{exe}" hook claude nonsense'], input=b"{}", capture_output=True)
    plain = subprocess.run(["pwsh", "-NoProfile", "-Command", "exit 2"], input=b"{}", capture_output=True)
    rows += ["", f"`pwsh -NoProfile -Command '& \"skinsuit.exe\" hook claude nonsense'` (the executable exits 2): exit {two.returncode}",
             f"`pwsh -NoProfile -Command 'exit 2'`: exit {plain.returncode}"]
    print("\n".join(rows))
    shutil.rmtree(work.parent, ignore_errors=True)


if __name__ == "__main__":
    main()
