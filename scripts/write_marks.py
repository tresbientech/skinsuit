"""Write skills/skinsuit/scripts/marks.py: the code points of the categories Mn and Mc below U+20000,
as ranges for a character class. Building them takes about 10 ms, so a hook reads them from the file
in place of building them at each start.

Run it with the Python of the executables, which `.github/workflows/test.yml` names, since the marks
follow the Unicode version of that Python.
"""

import pathlib
import unicodedata

OUT = pathlib.Path(__file__).resolve().parent.parent / "skills" / "skinsuit" / "scripts" / "marks.py"


def ranges():
    out, first = [], None
    for code in range(0x20001):
        mark = code < 0x20000 and unicodedata.category(chr(code)) in ("Mn", "Mc")
        if mark and first is None:
            first = code
        elif not mark and first is not None:
            out.append(f"\\u{first:04x}-\\u{code - 1:04x}" if code - 1 <= 0xFFFF else f"\\U{first:08x}-\\U{code - 1:08x}")
            first = None
    return "".join(out)


if __name__ == "__main__":
    OUT.write_text(f'"""The marks of Unicode {unicodedata.unidata_version}, from scripts/write_marks.py."""\n\n'
                   f'MARKS = "{ranges()}"\n', encoding="utf-8")
