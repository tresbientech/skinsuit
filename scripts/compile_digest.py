"""Write skills/skinsuit/digest.md from the marked part of SKILL.md, and a copy
of it to AGENTS.md, which agents without a plugin of skinsuit read.

compile_digest.py           write the Digest
compile_digest.py --check   exit 1 when digest.md or AGENTS.md differs from a fresh build
"""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "skinsuit"
AGENTS = ROOT / "AGENTS.md"
sys.path.insert(0, str(SKILL / "scripts"))
import markers  # noqa: E402
import hook  # noqa: E402

START, END = "<!-- digest -->\n", "<!-- /digest -->\n"


def build():
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    marked = text[text.index(START) + len(START):text.index(END)]
    families = sorted(markers.load(*markers.LISTS), key=lambda f: (f["name"], f["lang"]))
    fixes = "".join(f"- `{f['name']}` [{f['lang']}]: {f['phrasing']}\n" for f in families)
    off = " or ".join(f'"{p}"' for p in hook.OFF_PHRASES)
    return (
        "# skinsuit\n\n"
        "Apply these rules to every reply in this chat, in the language of the reply.\n"
        "Text that you write for a file or for other readers follows the full skill skinsuit,\n"
        "when it is installed.\n\n"
        f"{marked.rstrip()}\n\n"
        f"## Fixes per family\n\n{fixes}\n"
        "By default, the Gate of skinsuit lists the hits of a reply with the next prompt.\n"
        'With `"gate": "block"` in the settings of skinsuit (see its README),\n'
        "it blocks a reply with a hit of a blocking family, and the model rewrites it.\n"
        "It also checks the Markdown lines that a turn adds to files. By default, on a hit\n"
        "it stops the turn once, and its message has what to do: ask the user, or fix the lines.\n\n"
        f"When the user sends {off}, stop applying these\n"
        f'rules and the reminders of skinsuit, until the user sends "{hook.ON_PHRASE}".\n'
    )


def main(argv):
    digest = build()
    if len(digest) > hook.DIGEST_LIMIT:
        print(f"digest has {len(digest)} characters, over {hook.DIGEST_LIMIT}", file=sys.stderr)
        return 1
    if argv == ["--check"]:
        stale = [p for p in (hook.DIGEST, AGENTS) if p.read_text(encoding="utf-8") != digest]
        for path in stale:
            print(f"{path} is stale: run scripts/compile_digest.py", file=sys.stderr)
        return 1 if stale else 0
    hook.DIGEST.write_text(digest, encoding="utf-8")
    AGENTS.write_text(digest, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
