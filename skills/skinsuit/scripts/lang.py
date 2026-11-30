"""The language of a text, from its stopwords.

lang.py < reply.txt    print en, fr, or None when no language leads
"""

import collections
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import bans  # noqa: E402

WORD = re.compile(r"[^\W\d_]+")
MIN_STOPWORDS = 8


def detect(text, stopwords):
    """The language with the most stopwords in the prose of text, or None
    below MIN_STOPWORDS or on a tie."""
    words = [w.casefold() for w in WORD.findall(bans.strip(text))]
    counts = collections.Counter({lang: sum(w in stop for w in words) for lang, stop in stopwords.items()})
    ranked = counts.most_common(2)
    if ranked[0][1] < MIN_STOPWORDS or (len(ranked) == 2 and ranked[1][1] == ranked[0][1]):
        return None
    return ranked[0][0]


if __name__ == "__main__":
    print(detect(sys.stdin.read(), bans.stopwords(*bans.FILES)))
