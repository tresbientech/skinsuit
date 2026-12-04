"""The governed text of a Markdown text: what the Marker families read. Standard library only.

A fence, front matter, an HTML block, indented code, a blockquote line, a
heading and inline code are exempt. A line that the classifier cannot place
is read: a False hit costs less than a hidden tell.
"""

import re
import unicodedata

MARKER = r"(?:[-*+]|\d+[.)])"
INLINE_CODE = re.compile(r"`[^`\n]*`")
# A quotation on one line. Single quotes stay, since ’ is also the apostrophe.
QUOTED = re.compile(r'"[^"\n]*"|“[^”\n]*”|«[^»\n]*»')
# The fence of a list item can open on the line of its marker. A backtick
# after the opening run makes the line inline code.
FENCE = re.compile(rf"[ \t]*(?:{MARKER}[ \t]+)?(`{{3,}}(?!.*`)|~{{3,}})")
ITEM = re.compile(rf"[ \t]*{MARKER}(?:[ \t]+|$)")
HEADING = re.compile(r"[ \t]*#{1,6} ")
QUOTE = re.compile(r"[ \t]*>")
# A comment, a processing instruction or a declaration opens an HTML block,
# which ends at the line with its closing text.
MARKUP = re.compile(r"[ \t]{0,3}<(!--|\?|!(?=[A-Za-z]))")
MARKUP_END = {"!--": "-->", "?": "?>", "!": ">"}
NAME = r"[A-Za-z][A-Za-z0-9-]*"
ATTRIBUTE = r"""[ \t]+[A-Za-z_:][\w.:-]*(?:[ \t]*=[ \t]*(?:[^\s"'=<>`]+|'[^']*'|"[^"]*"))?"""
# One whole tag on the line, with the attribute syntax of CommonMark. A closing
# tag has no attribute. An autolink such as <https://example.com> has a colon
# after its name, and prose between angle brackets has punctuation.
TAG = re.compile(rf"[ \t]{{0,3}}<(?:/(?={NAME}[ \t]*>))?({NAME})(?:{ATTRIBUTE})*[ \t]*/?>[ \t]*$")
# The block of one of these tags ends at the first closing tag of the four, as
# in CommonMark. The block of any other tag ends at a blank line.
RAW = ("pre", "script", "style", "textarea")
RAW_END = re.compile(rf"</(?:{'|'.join(RAW)})>", re.I)
FIELD = re.compile(r"[a-z][a-z0-9_-]*:[ \t]+\S.*")
INDENT = re.compile(r"(?: {4}|\t)")


def front_matter(lines):
    """The count of the lines of the front matter at the top of lines, or 0.

    A Chat reply can start with a horizontal rule, so every line between the
    two rules must be blank, a comment or a field.
    """
    if lines[0] != "---" or "---" not in lines[1:]:
        return 0
    end = lines.index("---", 1)
    inside = lines[1:end]
    if not inside or not FIELD.fullmatch(inside[0]):
        return 0
    if all(not line.strip() or line.startswith("#") or FIELD.fullmatch(line) for line in inside):
        return end + 1
    return 0


def classify(lines):
    """The kind of each line: "prose", "heading" or "exempt"."""
    kinds = ["exempt"] * front_matter(lines)
    in_list, after_blank = False, True
    while len(kinds) < len(lines):
        i = len(kinds)
        line = lines[i]
        rest = range(i + 1, len(lines))
        if not line.strip():
            kinds.append("prose")
            after_blank = True
            continue
        if ITEM.match(line):
            in_list = True
        # Outside a list, a line with four spaces of indent is indented code
        # after a blank line. Elsewhere it goes on with its paragraph, so it
        # opens no fence, quote or heading.
        deep = not in_list and INDENT.match(line)
        end = None
        if deep:
            if after_blank:
                # The run goes on over blank lines, to its last indented line.
                end = i
                for j in rest:
                    if lines[j].strip() and not INDENT.match(lines[j]):
                        break
                    if lines[j].strip():
                        end = j
        elif fence := FENCE.match(line):
            run = fence.group(1)
            # A closing fence is a bare run of the same character, at least as long as the opening run.
            closing = re.compile(rf"[ \t]*{run[0]}{{{len(run)},}}[ \t]*$")
            end = next((j for j in rest if closing.match(lines[j])), len(lines) - 1)
        elif markup := MARKUP.match(line):
            ending = MARKUP_END[markup.group(1)]
            end = next((j for j in (i, *rest) if ending in lines[j]), len(lines) - 1)
        elif after_blank and (tag := TAG.match(line)):
            if tag.group(1).lower() in RAW and "</" not in tag.group(0):
                end = next((j for j in (i, *rest) if RAW_END.search(lines[j])), len(lines) - 1)
            else:
                end = next((j for j in rest if not lines[j].strip()), len(lines)) - 1
        elif QUOTE.match(line):
            end = i
        if end is None:
            kinds.append("heading" if not deep and HEADING.match(line) else "prose")
            # A list ends at a line without indent that follows a blank line and is no item.
            if after_blank and line[0] not in " \t" and not ITEM.match(line):
                in_list = False
        else:
            kinds += ["exempt"] * (end - i + 1)
        after_blank = False
    return kinds


FOLD = str.maketrans({"’": "'", "ʼ": "'", "ß": "ss", "ẞ": "ss", "\u00ad": None, "\u200b": None, "ـ": None})


def norm(text):
    """The text as the Marker families read it: NFKC, a straight apostrophe, ss for ß, no soft hyphen,
    zero-width space or tatweel. An entry of a marker list goes through the same function."""
    return unicodedata.normalize("NFKC", text).translate(FOLD)


def lines(text):
    """The lines of a text, with LF line ends. A line number counts from 1 in this list."""
    return text.replace("\r\n", "\n").split("\n")


def flat(text):
    """The normalized flat text, and the source line (from 1) of each of its lines.

    A prose line stays one line, with each inline code span and each quotation
    as one space. A run of exempt lines and headings is one empty line, because a
    Marker family that starts with ^\\s* would otherwise match the blank lines of the run.
    """
    source_lines = lines(text)
    out, source, previous = [], [], "prose"
    for number, (line, kind) in enumerate(zip(source_lines, classify(source_lines)), 1):
        if kind == "prose":
            out.append(QUOTED.sub(" ", INLINE_CODE.sub(" ", line)))
            source.append(number)
        elif previous == "prose":
            out.append("")
            source.append(number)
        previous = kind
    return norm("\n".join(out)), source


def sections(text, keep=None):
    """(first line, text) of each section under a heading, for the parser.

    Inline code is the word CODE, since a code span can be the subject of a
    sentence. A run of exempt lines is one empty line, so that the paragraphs
    around it stay apart. A section without text is left out. With keep, a set
    of line numbers, a prose line outside it counts as an exempt line.
    """
    source_lines = lines(text)
    found, previous = [(1, [])], "prose"
    for number, (line, kind) in enumerate(zip(source_lines, classify(source_lines)), 1):
        if keep is not None and kind == "prose" and number not in keep:
            kind = "exempt"
        if kind == "heading":
            found.append((number, []))
        elif kind == "prose":
            found[-1][1].append(INLINE_CODE.sub("CODE", line))
        elif previous != "exempt":
            found[-1][1].append("")
        previous = kind
    return [(first, "\n".join(body)) for first, body in found if "".join(body).strip()]


LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
EMPHASIS = re.compile(r"\*\*|__")
LIST_ITEM = re.compile(r"^[ \t]*(?:[-*+]|\d+\.)[ \t]+")
TABLE_ROW = re.compile(r"^[ \t]*\|")


def prose(section):
    """One section of governed.sections as one sentence-ended block per paragraph or list item.

    A list item without a final period would otherwise run into the next one as one sentence.
    """
    text = EMPHASIS.sub("", LINK.sub(r"\1", section))
    blocks, current = [], []
    for line in text.splitlines() + [""]:
        item = LIST_ITEM.match(line)
        if item or not line.strip() or TABLE_ROW.match(line):
            if current:
                blocks.append(" ".join(current))
            current = []
            if not item:
                continue
            line = line[item.end():]
        current.append(line.strip())
    return "\n\n".join(b if b.endswith((".", "!", "?")) else b.rstrip(":;,") + "." for b in blocks)
