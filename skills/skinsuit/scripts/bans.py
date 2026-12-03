"""Matcher for the regex bans, and the language of a text. Standard library only."""

import collections
import functools
import json
import pathlib
import re

import governed
import root

BANS_DIR = root.SKILL / "scripts" / "bans"
LISTS = tuple(sorted(BANS_DIR.glob("*.txt")))
# One stopword file per language; a new file there adds its language.
STOPWORDS = tuple(sorted(BANS_DIR.glob("*.json")))
WORD = re.compile(r"[^\W\d_]+")
MIN_STOPWORDS = 8
KEYS = {"Family": "name", "Lang": "lang", "Phrasing": "phrasing", "Block": "block", "Match": "match", "Clean": "clean"}


def plain(entry):
    """The pattern of a plain line: no case, words joined by blanks, and `*` inside a word for letters."""
    body = r"\s+".join(re.escape(word).replace(r"\*", r"[^\W\d_]*") for word in entry.split())
    left = r"(?<!\w)" if re.match(r"\w", entry) else ""
    right = r"(?!\w)" if re.search(r"\w$", entry) else ""
    return re.compile("(?i)" + left + body + right)


def read_list(path):
    """The family of one ban list, with its patterns compiled."""
    family = {"block": False, "match": [], "clean": [], "compiled": [], "exceptions": []}
    seen = set()
    for number, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        def fail(problem):
            raise ValueError(f"{path} line {number}: {problem}")
        line = line.strip()
        key, _, value = line[1:].partition(":")
        key, value = key.strip(), value.strip()
        if line.startswith("!"):
            if family["compiled"] or family["exceptions"] or key not in KEYS:
                continue
            if not value:
                fail(f"{key} is empty")
            if key in ("Match", "Clean"):
                family[KEYS[key]].append(value)
                continue
            if key in seen:
                fail(f"{key} appears twice")
            seen.add(key)
            if key == "Block" and value not in ("true", "false"):
                fail("Block must be true or false")
            if key == "Lang":
                tags = tuple(tag.strip() for tag in value.split(","))
                if "" in tags:
                    fail("Lang has an empty tag")
                family["lang"] = tags
            else:
                family[KEYS[key]] = value == "true" if key == "Block" else value
        elif line:
            exception = line.startswith("@@")
            entry = line[2:].strip() if exception else line
            try:
                pattern = re.compile(entry[1:-1]) if len(entry) > 1 and entry[0] == entry[-1] == "/" else plain(entry)
            except re.error as e:
                fail(f"the regex does not compile: {e}")
            if pattern.fullmatch(""):
                fail("the pattern matches the empty string")
            family["exceptions" if exception else "compiled"].append(pattern)
    for key in ("Family", "Lang", "Phrasing"):
        if key not in seen:
            raise ValueError(f"{path}: {key} is missing")
    for key in ("Match", "Clean"):
        if not family[KEYS[key]]:
            raise ValueError(f"{path}: {key} is missing")
    return family


@functools.lru_cache(maxsize=None)
def load(*paths):
    """The family of each ban list, in order."""
    return tuple(read_list(path) for path in paths)


@functools.lru_cache(maxsize=None)
def stopwords(*paths):
    """The stopwords of each language."""
    languages = {}
    for path in paths:
        data = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        languages[data["lang"]] = languages.get(data["lang"], frozenset()) | frozenset(data["stopwords"])
    return languages


def detect(flat, stopwords):
    """The language with the most stopwords in the flat text of governed.flat,
    or None below MIN_STOPWORDS or on a tie."""
    words = [w.casefold() for w in WORD.findall(flat)]
    counts = collections.Counter({lang: sum(w in stop for w in words) for lang, stop in stopwords.items()})
    ranked = counts.most_common(2)
    if ranked[0][1] < MIN_STOPWORDS or ranked[1][1] == ranked[0][1]:
        return None
    return ranked[0][0]


def speaks(family, language):
    """True when the family covers the language, by name or through `any`."""
    return language in family["lang"] or "any" in family["lang"]


def select(families, language):
    """The families of that language and of any language, or every family when
    no language is detected."""
    if language is None:
        return list(families)
    return [f for f in families if speaks(f, language)]


def find(flat, lines, families, exceptions):
    """Every hit in the flat text of governed.flat, in the order of the families, then of the text.

    A family has one hit per start, from the first of its patterns that matches there.
    A hit inside the span of one match of an exception is dropped.
    """
    spans = [m.span() for p in exceptions for m in p.finditer(flat)]
    hits = []
    for source, family in enumerate(families):
        found = {}
        for pattern in family["compiled"]:
            for m in pattern.finditer(flat):
                raw = m.group(0)
                # A pattern that starts with \s can begin on a blank line above the hit.
                start = m.start() + len(raw) - len(raw.lstrip())
                if not any(s <= start and m.end() <= e for s, e in spans):
                    found.setdefault(start, " ".join(raw.split())[:80])
        hits += [
            {"family": family["name"], "phrasing": family["phrasing"], "found": text,
             "line": lines[flat.count("\n", 0, start)], "start": start, "source": source}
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
    """The language of a Chat reply, and the first hit of each family."""
    language, hits = scan(text, settings)
    return language, first(hits)


def scan(text, settings):
    """The language of a file, and every hit."""
    flat, lines = governed.flat(text)
    language = detect(flat, settings["stopwords"])
    return language, find(flat, lines, settings["families"], settings["exceptions"])
