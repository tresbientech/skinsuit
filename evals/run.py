"""Evals for the skinsuit skill.

static: checks the shape of SKILL.md against static-checks.json. CI runs it.
corpus: prints the rate of hits of each family on text written by people, and
exits 1 when a family with "block" set is over the limit. CI runs it.
behavioral: asks the claude CLI to answer each case of cases.json with the
skill loaded, then grades the answers. It spends the tokens of the operator.
"""

import argparse
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

EVALS = pathlib.Path(__file__).resolve().parent
ROOT = EVALS.parent
SKILL_DIR = ROOT / "skills" / "skinsuit"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import bans  # noqa: E402
import governed  # noqa: E402

FRONTMATTER = re.compile(r"---\n(.*?)\n---\n", re.S)
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# A plain YAML value that starts with one of these, or that has ": " or " #",
# fails to parse in the installer of the skills CLI. Such a value needs quotes.
YAML_INDICATORS = tuple("-?:,[]{}#&*!|>%@`")
CORPUS = EVALS / "corpus"
WORD = re.compile(r"[^\W\d_]+")
BLOCK_LIMIT = 1.0  # hits per 10,000 words


def frontmatter_problems(text, folder):
    match = FRONTMATTER.match(text)
    if not match:
        return ["no frontmatter block"]
    fields, problems = {}, []
    for line in match.group(1).split("\n"):
        key, sep, value = line.partition(": ")
        if not sep:
            problems.append(f"not a `key: value` line: {line!r}")
            continue
        if key in fields:
            problems.append(f"duplicate key {key}")
        if value[:1] in ("'", '"'):
            if len(value) < 2 or value[-1] != value[0]:
                problems.append(f"unclosed quote in {key}")
            value = value[1:-1]
        elif value.startswith(YAML_INDICATORS) or ": " in value or " #" in value:
            problems.append(f"{key} needs quotes in strict YAML")
        fields[key] = value
    if sorted(fields) != ["description", "name"]:
        problems.append(f"keys are {sorted(fields)}, not name and description")
    name = fields.get("name", "")
    if not (NAME.fullmatch(name) and len(name) <= 64 and name == folder):
        problems.append(f"name {name!r} must match the folder {folder!r}")
    if not 0 < len(fields.get("description", "")) <= 1024:
        problems.append("description must have 1 to 1024 characters")
    return problems


def static(spec):
    """(id, description, problem or None) for each assertion."""
    path = ROOT / spec["skill_file"]
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    results = []
    for a in spec["assertions"]:
        kind = a["check"]
        if kind == "file_exists":
            problem = None if (ROOT / a["path"]).is_file() else f"{a['path']} is missing"
        elif kind == "agent_skill_frontmatter":
            problem = "; ".join(frontmatter_problems(text, path.parent.name)) or None
        elif kind == "contains":
            problem = None if a["text"] in text else f"{a['text']!r} is missing"
        elif kind == "order":
            first, second = text.find(a["first"]), text.find(a["second"])
            problem = None if 0 <= first < second else f"{a['first']!r} must come before {a['second']!r}"
        elif kind == "max_lines":
            count = len(text.splitlines())
            problem = None if count <= a["limit"] else f"{count} lines, over {a['limit']}"
        else:
            raise ValueError(f"unknown check {kind} in {a['id']}")
        results.append((a["id"], a["description"], problem))
    return results


def corpus(families):
    """Per family: hits, words and hits per 10,000 words, over the corpus files
    of its language. The prefix of a file name is its language."""
    texts = {}
    for path in sorted(CORPUS.glob("*.txt")):
        texts.setdefault(path.name.split("-")[0], []).append(governed.flat(path.read_text(encoding="utf-8")))
    rows = []
    for family in families:
        prose = [t for lang, of_lang in texts.items() if bans.select([family], lang) for t in of_lang]
        words = sum(len(WORD.findall(flat)) for flat, _ in prose)
        hits = sum(len(bans.find(flat, lines, [family])) for flat, lines in prose)
        rows.append((family, hits, words, hits * 10_000 / words if words else None))
    return rows


def prompt(case):
    parts = [(SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")]
    parts += [p.read_text(encoding="utf-8") for p in sorted((SKILL_DIR / "references").glob("*.md"))]
    parts.append("Follow the skill above.\n\n" + case["input"])
    return "\n\n".join(parts)


def grade(answer, case):
    """The problems of an answer: hits of the bans, missing facts, forbidden words."""
    flat, lines = governed.flat(answer)
    problems = [f"{h['family']}: {h['found']}" for h in bans.first(bans.find(flat, lines, bans.load(*bans.FILES)))]
    lower = answer.lower()
    for options in case["facts"]:
        if not any(o.lower() in lower for o in options):
            problems.append(f"missing fact: one of {options}")
    problems += [f"forbidden: {w}" for w in case["forbidden"] if w.lower() in lower]
    return problems


def ask(text, model):
    """The answer of the claude CLI to text. It spends the tokens of the operator."""
    # Without user settings, the operator's hooks, plugins and CLAUDE.md stay
    # out of the answer. The empty folder keeps a project's settings out too.
    cmd = ["claude", "-p", "--setting-sources", "project", "--tools", "", "--no-session-persistence"]
    cmd += ["--model", model] if model else []
    with tempfile.TemporaryDirectory() as empty:
        return subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=600, check=True, cwd=empty).stdout


def behavioral(cases, model, out):
    failed = 0
    for case in cases:
        answer = ask(prompt(case), model)
        if out:
            (out / f"{case['id']}.md").write_text(answer, encoding="utf-8")
        problems = grade(answer, case)
        failed += bool(problems)
        print(f"{'FAIL' if problems else 'PASS'} {case['id']}: {case['criteria']}")
        for p in problems:
            print(f"     {p}")
    print(f"{len(cases) - failed}/{len(cases)} cases pass")
    return failed


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("static")
    c = sub.add_parser("corpus")
    c.add_argument("bans_files", nargs="*", type=pathlib.Path, help="ban files; the shipped ones when left out")
    b = sub.add_parser("behavioral")
    b.add_argument("--model", help="model for the claude CLI; its default when left out")
    b.add_argument("--out", type=pathlib.Path, help="folder for the answers")
    args = ap.parse_args()

    if args.mode == "static":
        results = static(json.loads((EVALS / "static-checks.json").read_text(encoding="utf-8")))
        for id_, description, problem in results:
            print(f"{'FAIL' if problem else 'PASS'} {id_}: {description}" + (f": {problem}" if problem else ""))
        failed = sum(1 for r in results if r[2])
        print(f"{len(results) - failed}/{len(results)} checks pass")
        return 1 if failed else 0

    if args.mode == "corpus":
        over = 0
        for family, hits, words, rate in corpus(bans.load(*(args.bans_files or bans.FILES))):
            # "block" is optional in a ban file; a family without it only reminds.
            blocks = family.get("block", False)
            bad = blocks and (rate is None or rate > BLOCK_LIMIT)
            over += bad
            shown = "-" if rate is None else f"{rate:.2f}"
            print(f"{family['name']:26} {family['lang']:3} {hits:4} hits {words:6} words {shown:>6} per 10,000"
                  + ("  block" if blocks else "") + ("  OVER THE LIMIT" if bad else ""))
        return 1 if over else 0

    # CI must never spend the tokens of the operator.
    if os.environ.get("CI"):
        ap.error("the behavioral evals call the claude CLI, so they do not run in CI")
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    cases = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))["cases"]
    return 1 if behavioral(cases, args.model, args.out) else 0


if __name__ == "__main__":
    sys.exit(main())
