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
