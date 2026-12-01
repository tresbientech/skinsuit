#!/usr/bin/env python3
"""Checks Markdown against the writing rules of skinsuit.

TARGET is a Markdown file, or a git repo whose tracked Markdown is checked.
With a repo, PATHSPEC limits the scan to those repo-relative paths; with a
file, each further argument is another file.

The settings are those of the Gate: config.json of the config folder, then the
first .skinsuit.json from the repo, or from the folder of the first file, upward.
A family that is off there is not checked.

Exits 1 on a regex hit, a changed fact (--against), a parser hit missing from
the False hits list (--allow), or a parser rate above --rate-cap.
"""

import argparse
import fnmatch
import functools
import os
import pathlib
import re
import subprocess
import sys

# Under python -I, the directory of this script is not on the import path.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bans  # noqa: E402
import config  # noqa: E402
import governed  # noqa: E402
import parser_env  # noqa: E402

NO_PARSER = (
    "note: the parser checks need the venv of the parser "
    "(python3 skills/skinsuit/scripts/parser_env.py install); only the regex bans ran"
)
INSTALLED = re.compile(r"(^|/)(vendor|node_modules|contrib)/|^web/core/")
NUMBER = re.compile(r"(?:(?<!\w)[+-])?[0-9]+(?:[.,:/-][0-9]+)*[%‰]?")
ALLOWED_LINE = re.compile(r"^- `(.+?)` ([\w-]+): `(.*)`$")


@functools.lru_cache(maxsize=None)
def load_parser():
    """(readability module, spaCy pipeline, markdown-it parser), or None when one is missing."""
    try:
        import readability  # looks up WordNet at import
        from markdown_it import MarkdownIt
        nlp = readability.spacy.load(readability.MODEL)
    except (ImportError, LookupError, OSError):
        return None
    return readability, nlp, MarkdownIt("commonmark").enable("table")


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout


def tracked(repo, paths, skips):
    names = git(repo, "ls-files", "-z", "--", *paths).decode().split("\0")
    return [
        n for n in names
        if n.endswith(".md") and not INSTALLED.search(n) and not any(fnmatch.fnmatch(n, g) for g in skips)
    ]


def body(text):
    """LF line ends, with a leading front matter block blanked so that line numbers stay."""
    lines = text.replace("\r\n", "\n").split("\n")
    if lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        lines[: end + 1] = [""] * (end + 1)
    return "\n".join(lines)


def facts(text, md):
    headings, fences, links, numbers = [], [], set(), set()
    tokens = md.parse(body(text))
    for i, tok in enumerate(tokens):
        if tok.type == "heading_open":
            headings.append(tokens[i + 1].content)
        elif tok.type == "fence":
            fences.append((tok.info, tok.content))
        elif tok.type == "inline":
            for child in tok.children:
                if child.type == "link_open":
                    links.add(child.attrGet("href"))
                elif child.type == "image":
                    links.add(child.attrGet("src"))
                elif child.type == "text":
                    numbers.update(m.group(0) for m in NUMBER.finditer(child.content))
    return headings, fences, links, numbers


def differences(old, new, md):
    names = ("headings", "fences", "links", "numbers")
    return [
        f"{name} differ: {old_part!r} -> {new_part!r}"
        for name, old_part, new_part in zip(names, facts(old, md), facts(new, md))
        if old_part != new_part
    ]


def allowed(path):
    with open(path, encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    lines = lines[lines.index("## False hits") + 1:]
    return {m.groups() for m in map(ALLOWED_LINE.match, lines) if m}


def parser_hits(units, families, readability, nlp):
    """Hits of the parser families and word count for (name, line, section) units, parsed in one batch."""
    prepared = [readability.prose(section) for _, _, section in units]
    docs = iter(nlp.pipe([p for p in prepared if p], batch_size=32))
    hits, words = [], 0
    for (name, line, _), prose in zip(units, prepared):
        words += len(prose.split())
        if prose:
            doc = next(docs)
            for family in families:
                # A long-gaps finding quotes a sentence that can span lines; one line fits a False hits entry.
                hits += [(name, line, family, " ".join(found.split())) for found in readability.CHECKS[family](doc)]
    return hits, words


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip", action="append", default=[], metavar="GLOB", help="repo paths to leave out")
    ap.add_argument("--against", metavar="REV", help="fail when headings, fences, links or numbers differ from REV")
    ap.add_argument("--allow", metavar="FILE", help="parser hits listed under '## False hits' in FILE pass")
    ap.add_argument("--rate-cap", type=float, metavar="N", help="fail above N parser hits per 1,000 words")
    ap.add_argument("target")
    ap.add_argument("paths", nargs="*")
    args = ap.parse_intermixed_args(argv)

    repo = pathlib.Path(args.target) if pathlib.Path(args.target).is_dir() else None
    if repo is None and (args.against or args.skip):
        ap.error("--against and --skip need a git repo as TARGET")
    parser = load_parser()
    if parser is None and parser_env.status() == "ready" and not parser_env.in_venv():
        # The venv of the plugin has the parser; -S would hide its site-packages.
        cmd = [str(parser_env.python()), "-I", str(pathlib.Path(__file__).resolve()), *argv]
        return subprocess.run(cmd).returncode
    if parser is None:
        if args.against or args.allow or args.rate_cap is not None:
            ap.error("--against, --allow and --rate-cap need the parser. " + NO_PARSER)
        print(NO_PARSER, file=sys.stderr)
    readability, nlp, md = parser or (None, None, None)
    # The Gate walks up from the folder of the session as the host gives it, so no symlink is resolved here.
    root = pathlib.Path(os.path.abspath(repo or pathlib.Path(args.target).parent))
    try:
        settings = config.load(root)
    except (OSError, ValueError) as e:  # a person writes the settings files
        ap.error(str(e))
    for path in config.files(root):
        print(f"settings: {path}", file=sys.stderr)

    if repo is None:
        files = [(name, pathlib.Path(name)) for name in [args.target, *args.paths]]
    else:
        files = [(name, repo / name) for name in tracked(repo, args.paths, args.skip)]
    if args.against:
        try:
            rev = git(repo, "rev-parse", "--verify", args.against + "^{commit}").decode().strip()
        except subprocess.CalledProcessError:
            ap.error(f"unknown revision: {args.against}")
        at_rev = set(git(repo, "ls-tree", "-r", "--name-only", "-z", rev).decode().split("\0"))

    regex, units, problems = [], [], []
    for name, path in files:
        text = path.read_text(encoding="utf-8")
        language, found = bans.scan(text, settings)
        regex += [(name, h["line"], h["family"], h["found"]) for h in found]
        # The parser has an English model. A short draft has no detected language and is parsed too.
        if language in ("en", None):
            units += [(name, line, section) for line, section in governed.sections(text)]
        if args.against and name in at_rev:
            old = git(repo, "show", f"{rev}:{name}").decode()
            problems += [f"{name}: {d}" for d in differences(old, text, md)]

    parsed, words = parser_hits(units, settings["parser"], readability, nlp) if parser else ([], 0)
    for name, line, family, found in regex + parsed:
        print(f"{name}:{line} {family}: {found}")
    for problem in problems:
        print(problem)
    rate = len(parsed) / words * 1000 if words else 0
    if parser:
        print(f"{words} words, {len(parsed)} parser hits, {rate:.1f} per 1,000 words")

    unlisted = []
    if args.allow:
        listed = allowed(args.allow)
        unlisted = [h for h in parsed if (h[0], h[2], h[3]) not in listed]
        print(f"{len(unlisted)} parser hits not in the False hits list")
    over = args.rate_cap is not None and rate > args.rate_cap
    return int(bool(regex or problems or unlisted or over))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
