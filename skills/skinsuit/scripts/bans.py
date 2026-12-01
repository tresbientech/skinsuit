"""Matcher for the regex bans. Standard library only."""

import functools
import json
import pathlib
import re

import governed
import lang

BANS_DIR = pathlib.Path(__file__).resolve().with_name("bans")
# One ban file per language; a new file there adds its language.
FILES = tuple(sorted(BANS_DIR.glob("*.json")))

FENCE = re.compile(r"(?ms)^[ \t]*(?:```|~~~).*?^[ \t]*(?:```|~~~)[ \t]*$")
INLINE_CODE = governed.INLINE_CODE
BLOCKQUOTE = re.compile(r"(?m)^[ \t]*>.*$")
HEADING = re.compile(r"(?m)^[ \t]*#{1,6} .*$")


@functools.lru_cache(maxsize=None)
def load(*paths):
    """The families of each ban file, in order, with their patterns compiled."""
    families = []
    for path in paths:
        for family in json.loads(pathlib.Path(path).read_text(encoding="utf-8"))["families"]:
            families.append({**family, "compiled": [re.compile(p) for p in family["patterns"]]})
    return tuple(families)


@functools.lru_cache(maxsize=None)
def stopwords(*paths):
    """The stopwords of each language. A ban file that only adds families to a
    language has no stopwords."""
    languages = {}
    for path in paths:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        if "stopwords" in data:
            languages[data["lang"]] = languages.get(data["lang"], frozenset()) | frozenset(data["stopwords"])
    return languages


def select(families, language):
    """The families of that language and of any language."""
    return [f for f in families if f["lang"] in (language, "any")]


def find(flat, lines, families):
    """Every hit in the flat text of governed.flat, in the order of the families, then of the text.

    A family has one hit per start, from the first of its patterns that matches there.
    """
    hits = []
    for family in families:
        found = {}
        for pattern in family["compiled"]:
            for m in pattern.finditer(flat):
                raw = m.group(0)
                # A pattern that starts with \s can begin on a blank line above the hit.
                found.setdefault(m.start() + len(raw) - len(raw.lstrip()), " ".join(raw.split())[:80])
        hits += [
            {"family": family["name"], "phrasing": family["phrasing"], "found": text,
             "line": lines[flat.count("\n", 0, start)], "start": start}
            for start, text in sorted(found.items())
        ]
    return hits


def first(hits):
    """The first hit of each family."""
    families = {}
    for hit in hits:
        families.setdefault(hit["family"], hit)
    return list(families.values())


def gate(text, settings):
    """The language of a Chat reply, and the first hit of each family of that language."""
    flat, lines = governed.flat(text)
    language = lang.detect(flat, settings["stopwords"])
    return language, first(find(flat, lines, select(settings["families"], language)))


def scan(text, settings):
    """The language of a file, and every hit. A file with no detected language gets every family."""
    flat, lines = governed.flat(text)
    language = lang.detect(flat, settings["stopwords"])
    families = settings["families"] if language is None else select(settings["families"], language)
    return language, find(flat, lines, families)


def strip(text, keep_lines=False):
    """Drop spans the rules do not govern: code, and text quoted from elsewhere.

    With keep_lines, a fence becomes as many newlines as it spanned, so that
    line numbers stay. The default collapses it to one newline, because
    patterns that start with ^\\s* would otherwise match the blank lines.
    """
    fence = (lambda m: "\n" * m.group(0).count("\n")) if keep_lines else "\n"
    text = FENCE.sub(fence, text)
    text = INLINE_CODE.sub(" ", text)
    text = BLOCKQUOTE.sub("", text)
    text = HEADING.sub("", text)
    return text


def check(text, families, skip=()):
    """The first hit of each family, in the order of the families."""
    hits = []
    prose = strip(text)
    for family in families:
        if family["name"] in skip:
            continue
        for pattern in family["compiled"]:
            m = pattern.search(prose)
            if m:
                hits.append({
                    "family": family["name"],
                    "phrasing": family["phrasing"],
                    "found": m.group(0)[:80],
                })
                break
    return hits
