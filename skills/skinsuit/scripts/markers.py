"""Matcher for the marker lists, and the language of a text. Standard library only."""

import collections
import functools
import itertools
import pathlib
import re
import unicodedata

import governed
import root
from marks import MARKS

try:
    from re import _parser as regex_parser  # Python 3.11 and later, the Python of the executables
except ImportError:
    import sre_parse as regex_parser  # Python 3.10, the Python of QA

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
KEYS = {"Family": "name", "Phrasing": "phrasing", "Group": "group", "Group phrasing": "group_phrasing", "Block": "block",
        "Match": "match", "Clean": "clean"}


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
    The lookahead gives a match at every start, so overlapping entries both hit. `find` builds it
    for the entries that its text can match.
    """
    branches = []
    ordered = sorted(entries, key=lambda entry: (entry[1], entry[3], -entry[0]))
    for (left, right), group in itertools.groupby(ordered, key=lambda entry: (entry[1], entry[3])):
        branches.append(f"{left}(?:{'|'.join(words for _, _, words, _ in group)}){right}")
    return f"(?i)(?=({'|'.join(branches)}))"


def fold(text):
    """text in lowercase without combining marks: the form in which index keys, literals and a text
    compare, so that İ in a text meets the i of a key as the (?i) of a pattern does."""
    return "".join(char for char in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(char))


def index_key(entry):
    """(word, prefix) that a text needs for the normalized plain entry to match, or None when the entry
    needs no word. The word is the longest word of the entry that touches no `*`, with WORD as the text
    splits its words. Without one, it is the longest word before a `*`, with prefix True: a word of
    the text starts with it. An entry in a script without spaces has None, since its words are not
    words of the text."""
    if any(unicodedata.name(char, "").startswith(NO_SPACE) for char in entry):
        return None
    whole, before_star = [], []
    chunks = entry.split("*")
    for i, chunk in enumerate(chunks):
        for m in WORD.finditer(chunk):
            after = i > 0 and m.start() == 0
            before = i < len(chunks) - 1 and m.end() == len(chunk)
            if not after:
                (before_star if before else whole).append(fold(m.group()))
    if whole:
        return max(whole, key=len), False
    return (max(before_star, key=len), True) if before_star else None


def required_literals(source):
    """The literals, folded, one of which each match of the regex source contains; None when the
    regex has no such literal."""
    return _literals(regex_parser.parse(source))


def _literals(items):
    """The best set of literals of a parsed sequence: the one with the longest shortest member."""
    found, run = [], ""
    for op, av in items:
        if op is regex_parser.LITERAL:
            run += chr(av)
            continue
        if op in (regex_parser.AT, regex_parser.ASSERT, regex_parser.ASSERT_NOT):
            continue  # takes no character, so the run goes on
        found.append({fold(run)} if run else None)
        run = ""
        if op is regex_parser.SUBPATTERN:
            found.append(_literals(av[-1]))
        elif op is regex_parser.BRANCH:
            branches = [_literals(branch) for branch in av[1]]
            found.append(set().union(*branches) if all(branches) else None)
        elif op in (regex_parser.MAX_REPEAT, regex_parser.MIN_REPEAT) and av[0] >= 1:
            found.append(_literals(av[2]))
    found.append({fold(run)} if run else None)
    return max(filter(None, found), key=lambda literals: min(map(len, literals)), default=None)


def read_list(path, lang):
    """The family of one marker list in that language, with its patterns.

    A person writes a user list (setting `markers`), so each line is checked,
    and an error names its line."""
    family = {"lang": lang, "path": path, "group": None, "group_phrasing": None, "block": False, "match": [], "clean": [],
              "entries": [], "patterns": [], "exceptions": []}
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
            if family["entries"] or family["patterns"] or family["exceptions"] or key not in KEYS:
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
                family["exceptions" if exception else "patterns"].append(
                    pattern if exception else (entry[1:-1], required_literals(entry[1:-1])))
                continue
            entry = governed.norm(entry).strip()
            if not entry.strip("*"):
                fail("the pattern matches the empty string")
            left, words, right = plain(entry)
            if exception:
                family["exceptions"].append(re.compile(left + words + right, re.IGNORECASE))
            else:
                key, prefix = index_key(entry) or (None, False)
                family["entries"].append((key, prefix, (len(entry), left, words, right)))
    for key in ("Family", "Phrasing"):
        if key not in seen:
            raise ValueError(f"{path}: {key} is missing")
    for key, other in (("Group", "Group phrasing"), ("Group phrasing", "Group")):
        if key in seen and other not in seen:
            raise ValueError(f"{path}: {other} is missing")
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
    # norm changes no line break, so one call covers the whole file.
    text = governed.norm(pathlib.Path(path).read_text(encoding="utf-8"))
    for number, line in enumerate(text.splitlines(), 1):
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
        if line:
            words.append(line.casefold())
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
    and examples to the first one, which keeps its phrasing and its Block flag. The group is the one of the
    first list that has a group."""
    merged = {}
    for f in families:
        first = merged.setdefault((f["name"], f["lang"]), f)
        if first is not f:
            merged[(f["name"], f["lang"])] = {**first, **{k: first[k] or f[k] for k in ("group", "group_phrasing")},
                                             **{k: first[k] + f[k] for k in ("entries", "patterns", "exceptions", "match", "clean")}}
    return tuple(merged.values())


def find(flat, lines, families, exceptions):
    """Every hit in the flat text of governed.flat, in the order of the families, then of the text.

    A family has one hit per start, from the first of its patterns that matches there: its plain
    entries, then its regex lines. Only the entries whose index_key is in the words of the text, and
    the regex lines with one of their required_literals in the text, compile.
    A hit inside the span of one match of an exception is dropped.
    """
    spans = [m.span() for p in exceptions for m in p.finditer(flat)]
    folded = fold(flat)
    words = set(WORD.findall(folded))
    hits = []
    for source, family in enumerate(families):
        found = {}
        picked = [entry for key, prefix, entry in family["entries"]
                  if key is None or (any(w.startswith(key) for w in words) if prefix else key in words)]
        patterns = [(alternation(picked), 1)] if picked else []
        patterns += [(pattern, 0) for pattern, literals in family["patterns"]
                     if literals is None or any(literal in folded for literal in literals)]
        for pattern, group in patterns:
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
