"""Parser checks for four hard-to-read patterns from Clark, Martin and Mahowald (arXiv 2610.29162).

The long-gap limits were calibrated on whole chat replies. check.py runs the same
checks on each section of a Markdown file, under its rate cap.
"""

import json
import os
import pathlib

from nltk.corpus import wordnet as wn

import onnx_pipeline
from parser_families import DROPPED_THAT, INANIMATE_SUBJECT, LONG_GAPS, NOUN_STACK

ANIMATE_VERBS = {
    "want", "know", "think", "believe", "hope", "expect", "promise", "forget",
    "remember", "ask", "tell", "decide", "care", "try", "refuse", "insist",
    "complain", "misunderstand", "understand", "feel", "like", "love", "hate",
    "fear", "worry", "wish", "eat", "swallow", "bite", "chew", "live", "sleep",
    "fight", "pretend", "trust", "admit", "agree", "argue", "prefer", "notice",
    "ignore", "learn", "teach", "own", "claim", "demand", "enjoy", "intend",
    "realize", "suspect", "guess", "deserve", "hear", "lie", "cheat", "lose",
    "win", "hesitate", "forgive", "doubt", "assume", "mind", "bother", "name",
    "say", "hold", "keep", "carry", "give",
}
PRONOUN_SUBJECTS = {"it", "this", "that", "these", "those", "something", "nothing"}
ANIMATE_LEXNAMES = {"noun.person", "noun.animal", "noun.group"}
RELATIVIZERS = {"that", "which", "who", "whom", "whose"}
PERSON = wn.synset("person.n.01")
# Role nouns whose first WordNet sense is not a person.
ROLE_NOUNS = {"admin", "operator"}

# Sentence-length bins from the paper's Appendix B.3; sentences over 30 words fall outside them.
BINS = {"1-5": (1, 5), "6-10": (6, 10), "11-15": (11, 15), "16-20": (16, 20), "21-30": (21, 30)}
# Share of dependency arcs per bin in 1.8M words of posts from two StackExchange sites.
WEIGHTS = {"1-5": 0.0147, "6-10": 0.1011, "11-15": 0.2013, "16-20": 0.2515, "21-30": 0.4313}
# 95th percentile of the standardized mean arc of those posts, by the post's count of binned sentences.
LIMITS = [(4, 2.935), (9, 2.712), (14, 2.604), (10**6, 2.530)]


def noun_stacks(doc):
    hits, run = [], []
    for tok in list(doc) + [None]:
        if tok is not None and (tok.pos_ in {"NOUN", "PROPN"} or (tok.text == "-" and run)):
            run.append(tok)
            continue
        nouns = [t for t in run if t.text != "-"]
        if len(nouns) >= 3 and all(t.dep_ == "compound" for t in nouns[:-1]):
            hits.append(" ".join(t.text for t in run).replace(" - ", "-"))
        run = []
    return hits


def dropped_that(doc):
    hits = []
    for tok in doc:
        kids = list(tok.children)
        has_that = any(c.lower_ in RELATIVIZERS or c.tag_ in {"WDT", "WP", "WP$"} for c in kids)
        if has_that:
            continue
        noun_subject = any(c.dep_ == "nsubj" and c.pos_ in {"NOUN", "PROPN"} for c in kids)
        if tok.dep_ == "relcl" and any(c.dep_ == "nsubj" for c in kids):
            hits.append(f"{tok.head.text} ... {tok.text}")
        elif tok.dep_ == "ccomp" and tok.i > tok.head.i and noun_subject:
            hits.append(f"{tok.head.text} ... {tok.text}")
        elif tok.dep_ == "advcl" and any(c.lower_ == "so" and c.dep_ == "mark" for c in kids):
            hits.append(f"so ... {tok.text}")
    return hits


def is_animate(subj):
    if subj.pos_ == "PRON":
        return subj.lower_ not in PRONOUN_SUBJECTS
    if subj.ent_type_ in {"PERSON", "ORG", "NORP"}:
        return True
    if subj.lemma_.lower() in ROLE_NOUNS:
        return True
    synsets = wn.synsets(subj.lemma_.lower(), pos=wn.NOUN)
    if not synsets:
        return False
    # WordNet files person.n.01 itself under noun.Tops, not noun.person.
    sense = synsets[0]
    return sense.lexname() in ANIMATE_LEXNAMES or PERSON in [sense, *sense.closure(lambda s: s.hypernyms())]


def misparsed_verb(tok):
    """A plural noun with a direct object is a verb that the tagger read as a noun: "The build names the forms"."""
    stems = {tok.lemma_.lower(), tok.lower_[:-1], tok.lower_[:-3] + "y"}
    return tok.tag_ == "NNS" and bool(stems & ANIMATE_VERBS) and any(c.dep_ == "dobj" for c in tok.children)


def inanimate_subjects(doc):
    hits = [
        f"{tok.text} {tok.head.text}"
        for tok in doc
        if tok.dep_ == "nsubj" and tok.head.lemma_.lower() in ANIMATE_VERBS and not is_animate(tok)
    ]
    for tok in filter(misparsed_verb, doc):
        kids = [c for c in tok.children if c.dep_ == "nsubj"] or [c for c in tok.lefts if c.dep_ == "compound"]
        hit = f"{kids[0].text} {tok.text}" if kids and not is_animate(kids[0]) else None
        if hit and hit not in hits:
            hits.append(hit)
    return hits


def sentence_arc(sent):
    """(bin, total arc length, arc count), punctuation and root left out as in the paper."""
    words = [t for t in sent if not t.is_punct]
    pos = {t.i: n for n, t in enumerate(words)}
    arcs = [abs(pos[t.i] - pos[t.head.i]) for t in words if t.dep_ != "ROOT" and t.head.i in pos]
    b = next((k for k, (lo, hi) in BINS.items() if lo <= len(words) <= hi), None)
    return b, sum(arcs), len(arcs), max(arcs, default=0)


def long_gaps(doc):
    totals = {b: [0, 0] for b in BINS}
    binned = []
    for sent in doc.sents:
        b, total, count, longest = sentence_arc(sent)
        if b and count:
            totals[b][0] += total
            totals[b][1] += count
            binned.append((longest, sent.text))
    present = [b for b in BINS if totals[b][1]]
    if not present:
        return []
    mean = sum(WEIGHTS[b] * totals[b][0] / totals[b][1] for b in present) / sum(WEIGHTS[b] for b in present)
    limit = next(v for n, v in LIMITS if len(binned) <= n)
    if mean <= limit:
        return []
    worst = max(binned)[1]
    return [f"mean link {mean:.2f} > {limit:.2f} over {len(binned)} sentences; longest link in: {worst[:70]}"]


CHECKS = {
    NOUN_STACK: noun_stacks,
    DROPPED_THAT: dropped_that,
    INANIMATE_SUBJECT: inanimate_subjects,
    LONG_GAPS: long_gaps,
}


def job(model, src, out):
    """Parse the JSON list of texts in src, delete src, and write one object of findings per text to out through a rename."""
    src, out = pathlib.Path(src), pathlib.Path(out)
    texts = json.loads(src.read_text(encoding="utf-8"))
    src.unlink()
    nlp = onnx_pipeline.load(model)
    found = [{family: check(doc) for family, check in CHECKS.items()} for doc in nlp.pipe(texts, batch_size=32)]
    tmp = out.with_suffix(".tmp")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump(found, f)
    os.replace(tmp, out)
