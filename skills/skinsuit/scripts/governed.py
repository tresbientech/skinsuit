"""The governed text of a Markdown text: what the Ban families read. Standard library only.

A fence, front matter, an HTML block, indented code, a blockquote line, a
heading and inline code are exempt. A line that the classifier cannot place
is read: a False hit costs less than a hidden tell.
"""

import re

MARKER = r"(?:[-*+]|\d+[.)])"
INLINE_CODE = re.compile(r"`[^`\n]*`")
# The fence of a list item can open on the line of its marker. A backtick
# after the opening run makes the line inline code.
FENCE = re.compile(rf"[ \t]*(?:{MARKER}[ \t]+)?(`{{3,}}(?!.*`)|~{{3,}})")
ITEM = re.compile(rf"[ \t]*{MARKER}(?:[ \t]+|$)")
HEADING = re.compile(r"[ \t]*#{1,6} ")
QUOTE = re.compile(r"[ \t]*>")
COMMENT_OR_DECLARATION = re.compile(r"[ \t]{0,3}<(!--|[?!])")
# One whole tag on the line. An autolink such as <https://example.com> has a colon after its name.
TAG = re.compile(r"[ \t]{0,3}</?[A-Za-z][A-Za-z0-9-]*(?:[ \t/][^<>]*)?>[ \t]*$")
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
        fence, html = FENCE.match(line), COMMENT_OR_DECLARATION.match(line)
        if fence:
            run = fence.group(1)
            # A closing fence is a bare run of the same character, at least as long as the opening run.
            closing = re.compile(rf"[ \t]*{run[0]}{{{len(run)},}}[ \t]*$")
            end = next((j for j in rest if closing.match(lines[j])), len(lines) - 1)
        elif html and html.group(1) == "!--":
            end = next((j for j in (i, *rest) if "-->" in lines[j]), len(lines) - 1)
        elif html or (after_blank and TAG.match(line)):
            end = next((j for j in rest if not lines[j].strip()), len(lines)) - 1
        elif after_blank and not in_list and INDENT.match(line):
            end = i
            for j in rest:
                if lines[j].strip() and not INDENT.match(lines[j]):
                    break
                if lines[j].strip():
                    end = j
        elif QUOTE.match(line):
            end = i
        else:
            kinds.append("heading" if HEADING.match(line) else "prose")
            # A list ends at a line without indent that follows a blank line and is no item.
            if after_blank and line[0] not in " \t" and not ITEM.match(line):
                in_list = False
            after_blank = False
            continue
        kinds += ["exempt"] * (end - i + 1)
        after_blank = False
    return kinds


def flat(text):
    """The flat text, and the source line (from 1) of each of its lines.

    A prose line stays one line, with each inline code span as one space. A
    run of exempt lines and headings is one empty line, because a Ban family
    that starts with ^\\s* would otherwise match the blank lines of the run.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    out, source, previous = [], [], "prose"
    for number, (line, kind) in enumerate(zip(lines, classify(lines)), 1):
        if kind == "prose":
            out.append(INLINE_CODE.sub(" ", line))
            source.append(number)
        elif previous == "prose":
            out.append("")
            source.append(number)
        previous = kind
    return "\n".join(out), source


def sections(text):
    """(first line, text) of each section under a heading, for the parser.

    Inline code is the word CODE, since a code span can be the subject of a
    sentence. A run of exempt lines is one empty line, so that the paragraphs
    around it stay apart. A section without text is left out.
    """
    lines = text.replace("\r\n", "\n").split("\n")
    found, previous = [(1, [])], "prose"
    for number, (line, kind) in enumerate(zip(lines, classify(lines)), 1):
        if kind == "heading":
            found.append((number, []))
        elif kind == "prose":
            found[-1][1].append(INLINE_CODE.sub("CODE", line))
        elif previous != "exempt":
            found[-1][1].append("")
        previous = kind
    return [(first, "\n".join(body)) for first, body in found if "".join(body).strip()]
