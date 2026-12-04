"""Matcher for the marker lists, and the language of a text. Standard library only."""

import collections
import functools
import itertools
import pathlib
import re
import unicodedata

import governed
import root

MARKERS_DIR = root.SKILL / "scripts" / "markers"
LICENSES_DIR = MARKERS_DIR / "LICENSES"
# The folder of a shipped list is its language.
LISTS = tuple((path, folder.name) for folder in sorted(MARKERS_DIR.iterdir()) if folder != LICENSES_DIR
              for path in sorted(folder.glob("*.txt")))
# One or more stopword files per language; a new file there adds its language.
STOPWORDS = tuple(sorted((root.SKILL / "scripts" / "stopwords").glob("*.txt")))
KANA = 0.05
MIN_SCORE = 3.0
LEAD = 1.5
KEYS = {"Family": "name", "Phrasing": "phrasing", "Block": "block", "Match": "match", "Clean": "clean"}


def _marks():
    """The code points of the categories Mn and Mc below U+20000, as ranges for a character class."""
    ranges, first = [], None
    for code in range(0x20001):
        mark = code < 0x20000 and unicodedata.category(chr(code)) in ("Mn", "Mc")
        if mark and first is None:
            first = code
        elif not mark and first is not None:
            ranges.append(f"{chr(first)}-{chr(code - 1)}")
            first = None
    return "".join(ranges)


MARKS = _marks()
INSIDE = f"[\\w{MARKS}]"
WORD = re.compile(f"[^\\W\\d_](?:[^\\W\\d_]|[{MARKS}])*")
STAR = f"(?:[^\\W\\d_]|[{MARKS}])*"
# Scripts written without spaces: an entry that ends in one matches inside a word.
NO_SPACE = ("CJK", "HIRAGANA", "KATAKANA", "IDEOGRAPHIC", "THAI", "LAO", "KHMER", "MYANMAR")


def closed(char):
    """True when the edge character is a word character of a script with spaces."""
    return bool(re.match(INSIDE, char)) and not unicodedata.name(char, "").startswith(NO_SPACE)


def plain(entry):
    """The lookbehind, the words and the lookahead of the pattern of a normalized plain line.

    An edge character of a script with spaces gets a word edge. A `*` stands for letters and marks, and a leading `*` starts at the start of a word.
    """
    words = r"\s+".join(re.escape(word).replace(r"\*", STAR) for word in entry.split())
    left = f"(?<!{INSIDE})" if entry[0] == "*" or closed(entry[0]) else ""
    right = f"(?!{INSIDE})" if closed(entry[-1]) else ""
    return left, words, right


def alternation(entries):
    """The source of one pattern for the plain entries (length, left, words, right): one lookbehind and
    one lookahead per group of entries that share both, and the longest entry first in each group.

    Each edge is a class of about 900 characters, so a group shares it in place of a copy per entry.
    The lookahead gives a match at every start, so overlapping entries both hit. `find` compiles the
    source, because the hooks that scan no text load every list too.
    """
    branches = []
    ordered = sorted(entries, key=lambda entry: (entry[1], entry[3], -entry[0]))
    for (left, right), group in itertools.groupby(ordered, key=lambda entry: (entry[1], entry[3])):
        branches.append(f"{left}(?:{'|'.join(words for _, _, words, _ in group)}){right}")
    return f"(?i)(?=({'|'.join(branches)}))"


def read_list(path, lang):
    """The family of one marker list in that language, with its patterns.

    A person writes a user list (setting `markers`), so each line is checked,
    and an error names its line."""
    family = {"lang": lang, "block": False, "match": [], "clean": [], "patterns": [], "exceptions": []}
    entries = []
    seen = set()
    for number, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        def fail(problem):
            raise ValueError(f"{path} line {number}: {problem}")
        line = line.strip()
        key, _, value = line[1:].partition(":")
        key, value = key.strip(), value.strip()
        if line.startswith("!") and key == "Lang":
            fail("Lang is not a key of a marker list: the folder or the settings give the language")
        if line.startswith("!"):
            if family["patterns"] or family["exceptions"] or entries or key not in KEYS:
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
            family[KEYS[key]] = value == "true" if key == "Block" else value
        elif line:
            exception = line.startswith("@@")
            entry = line[2:].strip() if exception else line
            if len(entry) > 1 and entry[0] == entry[-1] == "/":
                try:
                    pattern = re.compile(entry[1:-1])
                except re.error as e:
                    fail(f"the regex does not compile: {e}")
                if pattern.fullmatch(""):
                    fail("the pattern matches the empty string")
                family["exceptions" if exception else "patterns"].append(pattern if exception else (entry[1:-1], 0))
                continue
            entry = governed.norm(entry).strip()
            if not entry.strip("*"):
                fail("the pattern matches the empty string")
            left, words, right = plain(entry)
            if exception:
                family["exceptions"].append(re.compile(left + words + right, re.IGNORECASE))
            else:
                entries.append((len(entry), left, words, right))
    if entries:
        family["patterns"].insert(0, (alternation(entries), 1))
    for key in ("Family", "Phrasing"):
        if key not in seen:
            raise ValueError(f"{path}: {key} is missing")
    for key in ("Match", "Clean"):
        if not family[KEYS[key]]:
            raise ValueError(f"{path}: {key} is missing")
    return family


@functools.lru_cache(maxsize=None)
def load(*lists):
    """The family of each marker list, from (path, language) pairs, in order."""
    return tuple(read_list(path, lang) for path, lang in lists)


def script(ch):
    """The script of a character: the first word of its Unicode name."""
    name = unicodedata.name(ch, "").partition(" ")[0]
    if name.startswith("IDEOGRAPHIC"):
        return "CJK"
    return "KATAKANA" if name == "KATAKANA-HIRAGANA" else name


def read_stopwords(path):
    """The language, the scripts and the words of one stopword file.

    A person writes a user stopword file (setting `markers`), so each line is
    checked, and an error names its line."""
    data = {}
    words = []
    for number, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        def fail(problem):
            raise ValueError(f"{path} line {number}: {problem}")
        line = line.strip()
        if len(data) < 2:
            if line and not line.startswith("!"):
                fail(f"{'Lang' if 'Lang' not in data else 'Script'} is missing")
            key, _, value = line[1:].partition(":")
            key, value = key.strip(), value.strip()
            if line.startswith("!") and key in ("Lang", "Script"):
                if key in data:
                    fail(f"{key} appears twice")
                if not value:
                    fail(f"{key} is empty")
                data[key] = value
            continue
        word = governed.norm(line).strip().casefold()
        if word:
            words.append(word)
    for key in ("Lang", "Script"):
        if key not in data:
            raise ValueError(f"{path}: {key} is missing")
    return {"lang": data["Lang"], "scripts": frozenset(s.strip() for s in data["Script"].split(",")), "words": words}


@functools.lru_cache(maxsize=None)
def stopwords(*paths):
    """The scripts and the weighted words of each language: a word weighs 1 over
    the number of languages that have it."""
    languages = {}
    for path in paths:
        data = read_stopwords(path)
        entry = languages.setdefault(data["lang"], {"scripts": frozenset(), "words": set()})
        entry["scripts"] |= data["scripts"]
        entry["words"] |= set(data["words"])
    owners = {}
    for entry in languages.values():
        for word in entry["words"]:
            owners[word] = owners.get(word, 0) + 1
    return {
        lang: {"scripts": e["scripts"], "words": {w: 1 / owners[w] for w in e["words"]}}
        for lang, e in languages.items()
    }


def detect(flat, stopwords):
    """(language, top) of the flat text of governed.flat.

    The scripts of the letters give the candidates, then the weighted stopwords
    rank them. The language, which picks the hits that can block, needs a score
    of MIN_SCORE and a lead of LEAD; the top score, which starts the parser,
    needs only the first place.
    """
    text = flat.casefold()
    letters = collections.Counter(script(ch) for ch in text if ch.isalpha())
    total = sum(letters.values())
    if not total:
        return None, None
    if letters["HIRAGANA"] + letters["KATAKANA"] >= KANA * total:
        return "ja", "ja"
    main = letters.most_common(1)[0][0]
    tokens = collections.Counter(WORD.findall(text))
    scores = {}
    for lang, entry in stopwords.items():
        if main not in entry["scripts"]:
            continue
        if not entry["scripts"].isdisjoint(NO_SPACE):
            scores[lang] = sum(weight * text.count(word) for word, weight in entry["words"].items())
        else:
            scores[lang] = sum(weight * tokens[word] for word, weight in entry["words"].items())
    if not scores:
        return None, None
    ranked = sorted(scores.items(), key=lambda item: -item[1]) + [(None, 0)]
    (first, high), (_, second) = ranked[0], ranked[1]
    top = first if high > 0 and high > second else None
    language = first if high >= MIN_SCORE and high >= LEAD * second else None
    return language, top


def speaks(family, language):
    """True when the family has the language or `any`."""
    return family["lang"] in (language, "any")


def select(families, language):
    """The families of that language and of any language, or every family when
    no language is detected."""
    if language is None:
        return list(families)
    return [f for f in families if speaks(f, language)]


def merge(families):
    """One family per name and language. A later list of a name and language adds its patterns, exceptions
    and examples to the first one, which keeps its phrasing and its Block flag."""
    merged = {}
    for f in families:
        first = merged.setdefault((f["name"], f["lang"]), f)
        if first is not f:
            merged[(f["name"], f["lang"])] = {**first, **{k: first[k] + f[k] for k in ("patterns", "exceptions", "match", "clean")}}
    return tuple(merged.values())


def find(flat, lines, families, exceptions):
    """Every hit in the flat text of governed.flat, in the order of the families, then of the text.

    A family has one hit per start, from the first of its patterns that matches there.
    A hit inside the span of one match of an exception is dropped.
    """
    spans = [m.span() for p in exceptions for m in p.finditer(flat)]
    hits = []
    for source, family in enumerate(families):
        found = {}
        for pattern, group in family["patterns"]:
            for m in re.compile(pattern).finditer(flat):
                raw = m.group(group)
                # A pattern that starts with \s can begin on a blank line above the hit.
                start = m.start(group) + len(raw) - len(raw.lstrip())
                if not any(s <= start and m.end(group) <= e for s, e in spans):
                    found.setdefault(start, " ".join(raw.split())[:80])
        hits += [
            {"family": family["name"], "lang": family["lang"], "phrasing": family["phrasing"], "found": text,
             "line": lines[flat.count("\n", 0, start)], "start": start, "source": source}
            for start, text in sorted(found.items())
        ]
    return hits


def distinct(hits, language):
    """One hit per name and start, in the order of hits: the lists of one name in two languages match the same
    text. The hit of the family in the language wins."""
    chosen = {}
    for hit in sorted(hits, key=lambda hit: hit["lang"] != language):
        chosen.setdefault((hit["family"], hit["start"]), id(hit))
    return [hit for hit in hits if chosen[(hit["family"], hit["start"])] == id(hit)]


def first(hits):
    """The first hit of each family, a family being a name in a language."""
    families = {}
    for hit in hits:
        families.setdefault((hit["family"], hit["lang"]), hit)
    return list(families.values())


def label(hit):
    """The name of the family of a hit, with its language."""
    return f'{hit["family"]} [{hit["lang"]}]'


def scan(text, settings):
    """The language, the top score and every hit of a text."""
    flat, lines = governed.flat(text)
    language, top = detect(flat, stopwords(*settings["stopwords"]))
    return language, top, find(flat, lines, settings["families"], settings["exceptions"])
