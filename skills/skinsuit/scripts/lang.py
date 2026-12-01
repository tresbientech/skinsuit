"""The language of a text, from its stopwords.

lang.py < reply.txt    print the code of the language, or None when no language leads
"""

import collections
import pathlib
import re
import sys

WORD = re.compile(r"[^\W\d_]+")
MIN_STOPWORDS = 8


def detect(flat, stopwords):
    """The language with the most stopwords in the flat text of governed.flat,
    or None below MIN_STOPWORDS or on a tie."""
    words = [w.casefold() for w in WORD.findall(flat)]
    counts = collections.Counter({lang: sum(w in stop for w in words) for lang, stop in stopwords.items()})
    ranked = counts.most_common(2)
    if ranked[0][1] < MIN_STOPWORDS or ranked[1][1] == ranked[0][1]:
        return None
    return ranked[0][0]


if __name__ == "__main__":
    # bans imports this module, so the two imports stay out of its top level.
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import bans
    import governed

    print(detect(governed.flat(sys.stdin.read())[0], bans.stopwords(*bans.FILES)))
