"""Copy the files that run on a user's machine into DEST.

ship.py DEST

The branch main has these files only, and dev has the whole tree. The publish
job of the workflow commits the copy onto main.
"""

import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHIPPED = (
    ".agents", ".claude-plugin", ".codex-plugin", "hooks", "skills/skinsuit", "scripts/install.py",
    "AGENTS.md", "GEMINI.md", "INSTALL.md", "LICENSE.txt", "README.md", "gemini-extension.json",
)


def main(dest):
    # --error-unmatch exits 1 when a path of SHIPPED is not tracked.
    listed = subprocess.run(["git", "ls-files", "-z", "--error-unmatch", "--", *SHIPPED],
                            cwd=ROOT, check=True, capture_output=True, text=True).stdout
    for name in listed.split("\0")[:-1]:
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
