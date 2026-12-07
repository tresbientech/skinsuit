"""Copy the files that run on a user's machine into DEST.

ship.py DEST [--main]

The branch dist has these files and the executables, and dev has the whole tree.
With --main the copy has no .py file: main has the text files only. The publish
job of the workflow commits the copies onto dist and main.
"""

import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = (
    ".agents", ".antigravity-plugin", ".claude-plugin", ".codex-plugin", "assets", "hooks", "hooks.json",
    "skills/skinsuit", "AGENTS.md", "GEMINI.md", "INSTALL.md", "LICENSE.txt", "README.md", "gemini-extension.json",
)


def main(dest, only_text):
    # --error-unmatch exits 1 when a path of SHIPPED is not tracked.
    listed = subprocess.run(["git", "ls-files", "-z", "--error-unmatch", "--", *SHIPPED],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout
    for name in listed.split("\0")[:-1]:
        if only_text and name.endswith(".py"):
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]), sys.argv[2:] == ["--main"])
