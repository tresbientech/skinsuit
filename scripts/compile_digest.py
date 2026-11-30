"""Write skills/skinsuit/digest.md from the marked part of SKILL.md.

compile_digest.py           write the Digest
compile_digest.py --check   exit 1 when digest.md differs from a fresh build
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skinsuit"
sys.path.insert(0, str(SKILL / "scripts"))
import bans  # noqa: E402
import hook  # noqa: E402

LIMIT = 10_000
START, END = "<!-- digest -->\n", "<!-- /digest -->\n"


def build():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    marked = text[text.index(START) + len(START):text.index(END)]
    families = bans.load(bans.BANS_FILE)
    fixes = "".join(f"- `{f['name']}`: {f['phrasing']}\n" for f in families)
    off = " or ".join(f'"{p}"' for p in hook.OFF_PHRASES)
    return (
        "# skinsuit\n\n"
        "Apply these rules to every reply in this chat, in the language of the reply.\n"
        "Text that you write for a file or for other readers follows the full skill skinsuit.\n\n"
        f"{marked}"
        f"## Fixes per family\n\n{fixes}\n"
        f"When the user sends {off}, stop applying these\n"
        f'rules and the reminders of skinsuit, until the user sends "{hook.ON_PHRASE}".\n'
    )


def main(argv):
    digest = build()
    if len(digest) > LIMIT:
        print(f"digest has {len(digest)} characters, over {LIMIT}", file=sys.stderr)
        return 1
    if argv == ["--check"]:
        current = hook.DIGEST.read_text(encoding="utf-8") if hook.DIGEST.is_file() else None
        if current != digest:
            print(f"{hook.DIGEST} is stale: run scripts/compile_digest.py", file=sys.stderr)
            return 1
        return 0
    hook.DIGEST.write_text(digest, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
