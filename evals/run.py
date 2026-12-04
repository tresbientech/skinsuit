"""Evals for the skinsuit skill.

static: checks the shape of SKILL.md against static-checks.json. CI runs it.
corpus: prints the rate of hits of each family on text written by people, and
exits 1 when a family with "block" set is over the limit. CI runs it.
behavioral: asks each model to answer each case of cases.json once per arm and
run, has judges score the answers, and appends the rows to results.jsonl. It
saves each answer in answers.jsonl before the judges run. It spends the tokens
of the operator.
report: prints the pass rate of each metric per arm and model from
results.jsonl, and a verdict per arm from the bootstrap intervals of its gaps
against the margins. It exits 0 when every candidate and every A/A arm passes
on all answers, 1 otherwise, and 2 when the rows are incomplete.
label: asks the operator for a verdict on a sample of answers per rubric item,
appends them to a labels file, and prints how many labels each judge matches.
"""

import argparse
import collections
import concurrent.futures
import datetime
import hashlib
import itertools
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata

EVALS = pathlib.Path(__file__).resolve().parent
ROOT = EVALS.parent
SKILL_DIR = ROOT / "skills" / "skinsuit"
sys.path.insert(0, str(SKILL_DIR / "scripts"))
import markers  # noqa: E402
import config  # noqa: E402
import governed  # noqa: E402
import hook  # noqa: E402
import parser_families  # noqa: E402
import parser_parts  # noqa: E402

FRONTMATTER = re.compile(r"---\n(.*?)\n---\n", re.S)
NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# A plain YAML value that starts with one of these, or that has ": " or " #",
# fails to parse in the installer of the skills CLI. Such a value needs quotes.
YAML_INDICATORS = tuple("-?:,[]{}#&*!|>%@`")
CORPUS = EVALS / "corpus"
WORD = re.compile(r"[^\W\d_]+")
BLOCK_LIMIT = 1.0  # hits per 10,000 words
MEAN_MARGIN = 1.0  # points of mean gap against the base, fixed before a run
MODEL_MARGIN = 3.0  # points of gap on one model
DRAWS = 1000  # draws of the bootstrap of the gaps
FIELD = 16  # bits of one count in the packed counts of the bootstrap
LABELS_PER_SIDE = 10  # answers to label per rubric item where the judges disagree, and as many where they agree
# The names of the environment variables that a CLI of a run gets: the shell, and the keys of the
# providers. Nothing else of the environment of the operator reaches a model, such as the CLAUDE_*
# variables of an agent shell. It covers the process environment only. The files of the real HOME,
# which claude reads for its credentials, are outside this boundary.
ENV_NAMES = ("PATH", "LANG", "LC_ALL", "TERM", "TMPDIR", "HOME",
             "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "OPENAI_API_KEY", "CODEX_API_KEY", "MISTRAL_API_KEY")
# In headless mode, vibe turns off every tool that --enabled-tools does not name. No tool has this name.
VIBE_NO_TOOLS = "none"
NO_COMMANDS = "You cannot run commands or read files here."

RUNNERS = ("claude", "codex", "vibe")
# One strong and one small model per vendor: a small model drops rules first. The claude models run
# by full id, since an alias such as opus moves to the next model. The vibe names are aliases in the
# config.toml of the operator.
OPUS = "claude:claude-opus-5-5"
MODELS = ["codex:gpt-6.2-sol", "codex:gpt-6-luna", "vibe:mistral-medium-3.5", "vibe:devstral-small",
          OPUS, "claude:claude-haiku-5-5"]
# The judge of an answer comes from another vendor than the model that wrote it.
VENDOR_JUDGE = {"codex": "vibe:mistral-large-4-0", "vibe": "codex:gpt-6.2-sol", "claude": "codex:gpt-6.2-sol"}
# The arbiter comes from the third vendor, so that no answer has a judge of its own vendor.
ARBITER = {"codex": OPUS, "vibe": OPUS, "claude": "vibe:mistral-large-4-0"}
JUDGES = {"vendor": VENDOR_JUDGE, "arbiter": ARBITER}
SENTENCE_CAP, BLOCK_CAP = 25, 180
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
JSON_OBJECT = re.compile(r"\{.*\}", re.S)
PARSER_HIT = re.compile(rf"^(\d+)\.md:\d+ ({'|'.join(parser_families.FAMILIES)}): ", re.M)
GATE_SUFFIX = "+gate"
GATE_PROMPT = """{prompt}

You replied:
<reply>
{answer}
</reply>

skinsuit: your last reply broke these rules. Fix them in this reply:
{hits}

Write your reply again with these fixed. Output only the reply.
"""
VIBE_CONFIG ="include_project_context = false\nenable_update_checks = false\nenable_auto_update = false\n\n"
JUDGE_PROMPT = """You grade one text against rules. You do not know who wrote it.

The writer got this task:
<task>
{task}
</task>

The writer produced this text:
<text>
{answer}
</text>

For each rule below, answer true when the text follows it and false when it breaks it.

{items}

Reply with one JSON object that maps each rule id to true or false, and nothing else.
"""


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


def words(flat):
    """The word count of a flat text. A run of letters of a script without spaces counts half its letters,
    any other run counts 1, and a combining mark joins the run before it."""
    total = 0
    for token in markers.WORD.findall(flat):
        letters = (ch for ch in token if unicodedata.category(ch) not in ("Mn", "Mc"))
        for spaceless, run in itertools.groupby(letters, lambda ch: markers.script(ch) in markers.NO_SPACE):
            total += len(list(run)) / 2 if spaceless else 1
    return total


def corpus(families, folder):
    """One row per family: hits, words and hits per 10,000 words, over the corpus files of its language.
    The prefix of a file name is its language; `any` reads every file."""
    texts = {}
    for path in sorted(folder.glob("*.txt")):
        texts.setdefault(path.name.split("-")[0], []).append(governed.flat(path.read_text(encoding="utf-8")))
    exceptions = tuple(p for f in families for p in f["exceptions"])
    rows = []
    for family in families:
        prose = [t for lang, of_lang in texts.items() if markers.speaks(family, lang) for t in of_lang]
        count = sum(words(flat) for flat, _ in prose)
        hits = sum(len(markers.find(flat, lines, [family], exceptions)) for flat, lines in prose)
        rows.append((family, hits, count, hits * 10_000 / count if count else None))
    return rows


def prompt(case, skill):
    """The text that a model answers: the skill of the arm, if any, the line on tools, then the case."""
    if skill is None:
        return f"{NO_COMMANDS}\n\n{case['input']}"
    return f"{skill}\n\nFollow the skill above.\n\n{NO_COMMANDS}\n\n{case['input']}"


def copy_secret(src, dst):
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(src.read_bytes())


def make_homes(root, runners):
    """A home for each of codex and vibe with the credentials of the operator
    and nothing else, so that no AGENTS.md, skill or hook of the operator
    reaches an answer. root is a private temporary folder."""
    homes = {}
    if "codex" in runners:
        homes["codex"] = root / "codex"
        homes["codex"].mkdir()
        copy_secret(pathlib.Path.home() / ".codex" / "auth.json", homes["codex"] / "auth.json")
    if "vibe" in runners:
        homes["vibe"] = root / "vibe"
        homes["vibe"].mkdir()
        copy_secret(pathlib.Path.home() / ".vibe" / ".env", homes["vibe"] / ".env")
        source = (pathlib.Path.home() / ".vibe" / "config.toml").read_text(encoding="utf-8")
        tables = [t for t in re.split(r"\n(?=\[)", source) if t.startswith(("[[providers]]", "[[models]]"))]
        # The Mistral API refuses a reasoning effort of max in headless runs, and accepts high.
        tables = [t.replace('thinking = "max"', 'thinking = "high"') for t in tables]
        (homes["vibe"] / "config.toml").write_text(VIBE_CONFIG + "\n".join(tables) + "\n", encoding="utf-8")
    return homes


def run_cli(cmd, text, cwd, env):
    base = {name: os.environ[name] for name in ENV_NAMES if name in os.environ}
    result = subprocess.run(cmd, input=text, capture_output=True, text=True, timeout=900, cwd=cwd,
                            env={**base, **env})
    if result.returncode:
        raise RuntimeError(f"{cmd[0]} exited {result.returncode}: {result.stderr[-500:]}")
    return result.stdout


def ask(spec, text, homes):
    """The answer of the model RUNNER:MODEL to text. It spends the tokens of the operator."""
    runner, model = spec.split(":", 1)
    with tempfile.TemporaryDirectory() as tmp:
        cwd = pathlib.Path(tmp) / "cwd"
        cwd.mkdir()
        if runner == "claude":
            # Without user settings, the hooks, plugins and CLAUDE.md of the operator stay out.
            cmd = ["claude", "-p", "--setting-sources", "project", "--tools", "", "--no-session-persistence",
                   "--model", model]
            return run_cli(cmd, text, cwd, {})
        if runner == "codex":
            out = pathlib.Path(tmp) / "answer.md"
            cmd = ["codex", "exec", "-m", model, "--ignore-user-config", "--ignore-rules", "--ephemeral",
                   "--skip-git-repo-check", "-s", "read-only", "-o", str(out), "-"]
            run_cli(cmd, text, cwd, {"CODEX_HOME": str(homes["codex"]), "HOME": str(homes["codex"])})
            return out.read_text(encoding="utf-8")
        # The prompt file stays outside the work folder, so that vibe does not read it as a project file.
        prompt_file = pathlib.Path(tmp) / "prompt.md"
        prompt_file.write_text(text, encoding="utf-8")
        cmd = ["vibe", "--prompt-file", str(prompt_file), "--model", model, "--max-turns", "3",
               "--enabled-tools", VIBE_NO_TOOLS]
        return run_cli(cmd, None, cwd, {"VIBE_HOME": str(homes["vibe"]), "HOME": str(homes["vibe"])})


def cli_version(runner):
    """The version line of the CLI of runner."""
    with tempfile.TemporaryDirectory() as tmp:
        return run_cli([runner, "--version"], None, tmp, {}).strip()


def verdict(reply, items):
    """The true or false of each rubric item in the reply of a judge."""
    match = JSON_OBJECT.search(reply)
    try:
        found = json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        found = None
    # A judge is a remote model, so its reply is checked before it counts.
    if not isinstance(found, dict) or sorted(found) != sorted(items) or not all(isinstance(v, bool) for v in found.values()):
        raise ValueError(f"no verdict for each rubric item: {reply[:300]!r}")
    return found


def judge(spec, case, answer, rubric, homes):
    """The verdict of one judge. The judge sees the task and the answer, never the model or the arm."""
    items = {i: rubric[i] for i in case["rubric"]}
    shown = json.dumps(items, indent=1, ensure_ascii=False)
    return verdict(ask(spec, JUDGE_PROMPT.format(task=case["input"], answer=answer, items=shown), homes), items)


def judge_of(name, spec):
    """The model of the judge NAME, vendor or arbiter, for answers of the model spec."""
    return JUDGES[name][spec.split(":")[0]]


class Gate:
    """The checks of the Gate on a reply: every marker family, and the parser when English has
    the top score, once the parser is installed. Each reply starts one run of the parser runtime."""

    def __init__(self, settings):
        self.settings = settings
        self.parser = parser_parts.parts() if settings["parser"] else None
        if settings["parser"] and not self.parser:
            print("The parser is not installed, so the gate runs the marker lists only.", file=sys.stderr)

    def hits(self, text):
        language, top, found = markers.scan(text, self.settings)
        hits = hook.labelled(markers.first(markers.distinct(found, language)))
        if top == "en" and self.parser:
            with tempfile.TemporaryDirectory() as tmp:
                src, out = pathlib.Path(tmp, "texts.json"), pathlib.Path(tmp, "found.json")
                src.write_text(json.dumps([hook.prose(text)]), encoding="utf-8")
                subprocess.run(parser_parts.command(self.parser, src, out), check=True)
                [found] = json.loads(out.read_text(encoding="utf-8"))
            hits += hook.findings(found, self.settings["parser"])
        return hits


ANSWERS_LOCK = threading.Lock()


def one(key, case, skill, gate, judges, rubric, homes, answers, saved, cli):
    """The row of one key. The answer goes to the file answers before the judges run, so that a
    judge that fails costs no new answer. saved is the line of that file for the key, or None.
    cli is the version line of the CLI that answers."""
    arm, spec, case_id, run = key
    if saved:
        answer, gated, seconds = saved["answer"], saved["gated"], saved["seconds"]
        about = {name: saved[name] for name in ("time", "cli", "skill")}
    else:
        about = {"time": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "cli": cli,
                 "skill": skill and hashlib.sha256(skill.encode("utf-8")).hexdigest()}
        start = time.monotonic()
        answer = ask(spec, prompt(case, skill), homes)
        seconds = {"answer": round(time.monotonic() - start)}
        gated = {}
        hits = gate.hits(answer) if gate else []
        if hits:
            # The hook gives the hits with the next prompt; here the model gets them with its own reply.
            start = time.monotonic()
            follow = GATE_PROMPT.format(prompt=prompt(case, skill), answer=answer, hits=hook.listing(hits))
            gated = {"first": answer, "gate": [f"{h['family']}: {h['found']}" for h in hits]}
            answer = ask(spec, follow, homes)
            seconds["gate"] = round(time.monotonic() - start)
        line = {"arm": arm, "model": spec, "case": case_id, "run": run, **about, "answer": answer,
                "gated": gated, "seconds": seconds}
        with ANSWERS_LOCK, answers.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    scored = {}
    for name in judges:
        by = judge_of(name, spec)
        start = time.monotonic()
        scored[name] = {"by": by, "items": judge(by, case, answer, rubric, homes)}
        seconds[name] = round(time.monotonic() - start)
    return {"arm": arm, "model": spec, "case": case_id, "run": run, **about, "answer": answer, "judges": scored,
            "seconds": seconds, **gated}


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def behavioral(spec, arms, models, runs, judges, out, jobs):
    """Answer and judge every missing row, so that a second call resumes a broken run. A row that
    has an answer in answers.jsonl and no line in results.jsonl runs its judges again only."""
    path, answers = out / "results.jsonl", out / "answers.jsonl"
    done = {(r["arm"], r["model"], r["case"], r["run"]) for r in (read_rows(path) if path.exists() else [])}
    saved = {(r["arm"], r["model"], r["case"], r["run"]): r for r in (read_rows(answers) if answers.exists() else [])}
    todo = [((arm, model, case["id"], run), case, skill, gated)
            for arm, skill, gated in arms for model in models for case in spec["cases"]
            for run in range(1, runs + 1) if (arm, model, case["id"], run) not in done]
    random.shuffle(todo)  # the arms of one round mix in time
    runners = {m.split(":")[0] for m in models}
    for name in judges:
        runners |= {judge_of(name, m).split(":")[0] for m in models}
    gate = Gate(config.load(EVALS)) if any(gated for _, _, gated in arms) else None
    versions = {runner: cli_version(runner) for runner in {m.split(":")[0] for m in models}}
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        homes = make_homes(pathlib.Path(tmp), runners)
        futures = {pool.submit(one, key, case, skill, gate if gated else None, judges, spec["rubric"], homes,
                               answers, saved.get(key), versions[key[1].split(":")[0]]): key
                   for key, case, skill, gated in todo}
        with path.open("a", encoding="utf-8") as f:
            for count, future in enumerate(concurrent.futures.as_completed(futures), 1):
                key = " ".join(map(str, futures[future]))
                try:
                    row = future.result()
                except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as e:
                    failed += 1
                    print(f"FAIL {key}: {e}", file=sys.stderr)
                    continue
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(f"{count}/{len(todo)} {key} {row['seconds']}", flush=True)
    print(f"{len(todo) - failed} rows written, {failed} failed; run again to retry them")
    return failed


def mentions(text, phrase):
    """True when text has phrase as whole words, in any case. A phrase that ends in a letter also
    matches with the ending s, es, d, ed or ing, and one that ends in a digit with a unit, such as 20s."""
    head = r"(?<!\w)" if re.match(r"\w", phrase) else ""
    if phrase[-1].isdigit():
        tail = r"[^\W\d_]*(?!\w)"
    elif re.match(r"[^\W\d_]", phrase[-1]):
        tail = r"(?:s|es|d|ed|ing)?(?!\w)"
    else:
        tail = ""
    return re.search(head + re.escape(phrase) + tail, text, re.I) is not None


def checks(answer, case, settings):
    """The language and the top score of an answer, and its deterministic metrics, each True when the answer passes."""
    language, top, hits = markers.scan(answer, settings)
    hit = {(h["family"], h["lang"]) for h in hits}
    of = language or case_language(case, settings)
    families = markers.select(settings["families"], of)
    result = {f"marker:{f['lang']}:{f['name']}": (f["name"], f["lang"]) not in hit for f in families}
    lower = answer.lower()
    if case["facts"]:
        result["facts"] = all(any(mentions(answer, o) for o in options) for options in case["facts"])
    if case["forbidden"]:
        result["forbidden"] = not any(w.lower() in lower for w in case["forbidden"])
    if case["surface"] == "written":
        blocks = [text for _, text in governed.sections(answer)]
        result["cap:block"] = all(len(WORD.findall(b)) <= BLOCK_CAP for b in blocks)
        result["cap:sentence"] = all(len(WORD.findall(s)) <= SENTENCE_CAP for b in blocks for s in SENTENCE.split(b))
    return top, result


def parser_hits(answers):
    """The parser families that hit each answer, by index. The parser must be installed: main checks it."""
    with tempfile.TemporaryDirectory() as tmp:
        names = []
        for i, answer in answers.items():
            (pathlib.Path(tmp) / f"{i}.md").write_text(answer, encoding="utf-8")
            names.append(f"{i}.md")
        if not names:
            return {}
        result = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "check.py"), *names],
                                capture_output=True, text=True, cwd=tmp)
    if " parser hits, " not in result.stdout:
        raise RuntimeError(f"the parser did not run: {result.stdout[-300:]!r} {result.stderr[-300:]!r}")
    found = {}
    for i, family in PARSER_HIT.findall(result.stdout):
        found.setdefault(int(i), set()).add(family)
    return found


def case_language(case, settings):
    """The language of the input of a case, or None."""
    return markers.detect(governed.flat(case["input"])[0], markers.stopwords(*settings["stopwords"]))[0]


def case_languages(spec, settings):
    """{case id: the language of its input, or None}."""
    return {c["id"]: case_language(c, settings) for c in spec["cases"]}


def score_rows(rows, spec, settings, judge_name):
    """One {metric: (passes, total)} per row, in the order of rows. A check counts once. A rubric
    item counts once per judge of judge_name that scored the row: both counts each verdict of the
    two judges as half of the item."""
    cases = {c["id"]: c for c in spec["cases"]}
    names = tuple(JUDGES) if judge_name == "both" else (judge_name,)
    english, scored = {}, []
    for i, row in enumerate(rows):
        case = cases[row["case"]]
        top, passed = checks(row["answer"], case, settings)
        if top == "en":
            english[i] = row["answer"]
        result = {metric: (int(value), 1) for metric, value in passed.items()}
        verdicts = [row["judges"][name]["items"] for name in names if name in row["judges"]]
        if verdicts:
            result.update({f"judge:{item}": (sum(v[item] for v in verdicts), len(verdicts)) for item in case["rubric"]})
        scored.append(result)
    hits = parser_hits(english)
    for i in english:
        scored[i].update({f"parser:{f}": (int(f not in hits.get(i, set())), 1) for f in settings["parser"]})
    return scored


def tabulate(rows, scored, language_of):
    """{(arm, model, language of the case, metric): [passes, total]} over the rows."""
    table = {}
    for row, result in zip(rows, scored):
        for metric, (passes, total) in result.items():
            cell = table.setdefault((row["arm"], row["model"], language_of[row["case"]], metric), [0, 0])
            cell[0] += passes
            cell[1] += total
    return table


def pool(table, languages):
    """{(arm, model, metric): [passes, total]} summed over the case languages in languages."""
    pooled = {}
    for (arm, model, language, metric), cell in table.items():
        if language in languages:
            total = pooled.setdefault((arm, model, metric), [0, 0])
            total[0] += cell[0]
            total[1] += cell[1]
    return pooled


def rate(cell):
    return 100 * cell[0] / cell[1]


def aa_check(pooled, base, aa):
    """({A/A arm: (mean gap, {model: gap})}, {candidate: the same}) of a pooled table, as point estimates.

    A gap is the score of the base minus the score of the arm, signed, so that gains offset losses.
    The score of an arm on a model is its mean pass rate over the metrics that every arm has on that
    model."""
    metrics_of = {}
    for arm, model, metric in pooled:
        metrics_of.setdefault(model, {}).setdefault(arm, set()).add(metric)
    shared = {model: set.intersection(*of_arm.values()) for model, of_arm in metrics_of.items()}

    def score(arm, model):
        return sum(rate(pooled[(arm, model, metric)]) for metric in shared[model]) / len(shared[model])

    def gaps(arm):
        by_model = {m: score(base, m) - score(arm, m) for m, of_arm in metrics_of.items() if {arm, base} <= set(of_arm)}
        return sum(by_model.values()) / len(by_model), by_model

    candidates = sorted({arm for of_arm in metrics_of.values() for arm in of_arm} - {base, *aa})
    return {arm: gaps(arm) for arm in aa}, {arm: gaps(arm) for arm in candidates}


def bootstrap(rows, scored, language_of, of_block, base):
    """{arm: (draws of the mean gap, {model: draws of the gap})} against base, over DRAWS paired
    draws. A draw picks the cases of a model with replacement, the same for every arm of the model,
    then the runs of each picked case with replacement, per arm. random.Random(0) makes the draws
    repeat. The pass counts of a row are packed in one integer, FIELD bits per metric, so that a sum
    of integers adds all metrics at once."""
    index = {m: i for i, m in enumerate(sorted({m for result in scored for m in result}))}
    cells = {}
    for row, result in zip(rows, scored):
        if language_of[row["case"]] not in of_block:
            continue
        passes = sum(p << (FIELD * index[m]) for m, (p, _) in result.items())
        totals = sum(t << (FIELD * index[m]) for m, (_, t) in result.items())
        runs = cells.setdefault(row["model"], {}).setdefault(row["arm"], {}).setdefault(row["case"], [])
        runs.append((passes, totals))
    mask = (1 << FIELD) - 1
    shared = {}
    for model, of_arm in cells.items():
        present = []
        for of_case in of_arm.values():
            total = sum(t for runs in of_case.values() for _, t in runs)
            present.append({i for i in index.values() if total >> (FIELD * i) & mask})
        shared[model] = sorted(set.intersection(*present))
    rng = random.Random(0)
    out = {}
    for _ in range(DRAWS):
        by_arm = {}
        for model in sorted(cells):
            of_arm = cells[model]
            picked = rng.choices(sorted(of_arm[base]), k=len(of_arm[base]))
            sums = {}
            for arm in sorted(of_arm):
                passes = totals = 0
                for case in picked:
                    for p, t in rng.choices(of_arm[arm][case], k=len(of_arm[arm][case])):
                        passes += p
                        totals += t
                sums[arm] = (passes, totals)
            usable = [i for i in shared[model] if all(t >> (FIELD * i) & mask for _, t in sums.values())]
            for arm, (passes, totals) in sums.items():
                by_arm.setdefault(arm, {})[model] = sum(
                    100 * (passes >> (FIELD * i) & mask) / (totals >> (FIELD * i) & mask) for i in usable) / len(usable)
        of_base = by_arm.pop(base)
        for arm, scores in by_arm.items():
            gaps = {m: of_base[m] - s for m, s in scores.items()}
            means, of_model = out.setdefault(arm, ([], {}))
            means.append(sum(gaps.values()) / len(gaps))
            for m, g in gaps.items():
                of_model.setdefault(m, []).append(g)
    return out


def interval(draws):
    """The 95% interval of the draws of one gap."""
    s = sorted(draws)
    return s[int(0.025 * len(s))], s[int(0.975 * len(s)) - 1]


def candidate_verdict(mean, by_model):
    """PASS, FAIL or UNDECIDED of a candidate from the intervals (low, high) of its gaps."""
    if mean[1] <= MEAN_MARGIN and all(hi <= MODEL_MARGIN for _, hi in by_model.values()):
        return "PASS"
    if mean[0] > MEAN_MARGIN or any(lo > MODEL_MARGIN for lo, _ in by_model.values()):
        return "FAIL"
    return "UNDECIDED"


def aa_verdict(mean, by_model):
    """PASS, NOT REPEATABLE or UNDECIDED of an A/A arm from the intervals of its signed gaps."""
    pairs = [(mean, MEAN_MARGIN), *((iv, MODEL_MARGIN) for iv in by_model.values())]
    if any(lo > margin or hi < -margin for (lo, hi), margin in pairs):
        return "NOT REPEATABLE"
    if all(lo >= -margin and hi <= margin for (lo, hi), margin in pairs):
        return "PASS"
    return "UNDECIDED"


def agreement(rows):
    """Lines that compare the arbiter with the vendor judge, on the rows that have both."""
    both = [r for r in rows if set(JUDGES) <= set(r["judges"])]
    if not both:
        return []
    same, passes = {}, {}
    for r in both:
        vendor, arbiter = r["judges"]["vendor"], r["judges"]["arbiter"]
        cell = same.setdefault((arbiter["by"], vendor["by"]), [0, 0])
        tally = passes.setdefault((r["model"].split(":")[0], arbiter["by"]), [0, 0, 0])
        for item, value in vendor["items"].items():
            cell[0] += value == arbiter["items"][item]
            cell[1] += 1
            tally[0] += value
            tally[1] += arbiter["items"][item]
            tally[2] += 1
    lines = [f"{a} agrees with {v} on {rate(c):.0f}% of {c[1]} items" for (a, v), c in sorted(same.items())]
    lines += [f"On {runner} answers, {a} passes {100 * t[1] / t[2]:.0f}% and the vendor judge {100 * t[0] / t[2]:.0f}%"
              for (runner, a), t in sorted(passes.items())]
    return lines


def report(rows, spec, settings, base, aa, judge_name):
    scored = score_rows(rows, spec, settings, judge_name)
    language_of = case_languages(spec, settings)
    table = tabulate(rows, scored, language_of)
    languages = set(language_of.values())
    pooled = pool(table, languages)
    arms = sorted({r["arm"] for r in rows}, key=lambda a: (a != base, a))
    models = sorted({r["model"] for r in rows})
    names = sorted({m for _, _, m in pooled})
    print(f"Pass rate in % per model; judge: {judge_name}; base arm: {base}")
    for arm in arms:
        print(f"\n## {arm}\n")
        print(f"{'metric':32}" + "".join(f"{m.split(':', 1)[1]:>22}" for m in models))
        falls = []
        for metric in names:
            cells = []
            for model in models:
                cell, before = pooled.get((arm, model, metric)), pooled.get((base, model, metric))
                if cell is None:
                    cells.append(f"{'-':>22}")
                    continue
                text = f"{rate(cell):.0f} (n={cell[1]})"
                if arm != base and before:
                    text += f" {rate(cell) - rate(before):+.0f}"
                    falls.append((rate(cell) - rate(before), metric, model, rate(before), rate(cell)))
                cells.append(f"{text:>22}")
            print(f"{metric:32}" + "".join(cells))
        if falls and min(falls)[0] < 0:
            _, metric, model, before, after = min(falls)
            print(f"\nLargest fall against {base}: {metric} on {model}, from {before:.0f} to {after:.0f}")
    present = {(r["arm"], language_of[r["case"]]) for r in rows}
    blocks = [("all answers", languages)]
    blocks += [(f"{language} answers, printed only", {language}) for language in sorted(languages, key=str)
               if all((arm, language) in present for arm in (base, *aa))]
    passed_all = True
    for title, of_block in blocks:
        noise, results = aa_check(pool(table, of_block), base, aa)
        draws = bootstrap(rows, scored, language_of, of_block, base)
        print(f"\nOn {title}, against {base}: margins {MEAN_MARGIN:.1f} on the mean gap, {MODEL_MARGIN:.1f} on one model;"
              f" gaps with their {DRAWS}-draw 95% intervals")
        verdicts = []
        for arm, points in [*noise.items(), *results.items()]:
            is_aa = arm in noise
            mean = interval(draws[arm][0])
            by_model = {m: interval(g) for m, g in draws[arm][1].items()}
            verdict = (aa_verdict if is_aa else candidate_verdict)(mean, by_model)
            n = sum(r["arm"] == arm and language_of[r["case"]] in of_block for r in rows)
            print(f"  {'A/A ' if is_aa else ''}{verdict} {arm:20} mean gap {points[0]:+5.1f} [{mean[0]:+.1f}, {mean[1]:+.1f}], n={n}")
            for model, gap in points[1].items():
                print(f"      {model:28} gap {gap:+5.1f} [{by_model[model][0]:+.1f}, {by_model[model][1]:+.1f}]")
            verdicts.append((is_aa, verdict))
        if of_block is languages:
            passed_all = all(v == "PASS" for _, v in verdicts)
            if any(v == "NOT REPEATABLE" for is_aa, v in verdicts if is_aa):
                print("The run is not repeatable: an A/A arm is outside a margin.")
    for line in agreement(rows):
        print(line)
    return 0 if passed_all else 1


def cell_problems(rows):
    """The cells (arm, model) that lack a row or repeat one, over the full grid of every arm, model,
    case and run that the rows have."""
    keys = collections.Counter((r["arm"], r["model"], r["case"], r["run"]) for r in rows)
    arms, models, cases, runs = ({key[i] for key in keys} for i in range(4))
    problems = []
    for arm, model in itertools.product(sorted(arms), sorted(models)):
        counts = [keys[(arm, model, case, run)] for case, run in itertools.product(cases, runs)]
        if 0 in counts:
            problems.append(f"{arm} on {model} lacks {counts.count(0)} of {len(counts)} rows: run behavioral again")
        repeats = sum(count - 1 for count in counts if count > 1)
        if repeats:
            problems.append(f"{arm} on {model} has {repeats} duplicate rows")
    return problems


def label_sample(rows, item, cases):
    """The rows to label on item: LABELS_PER_SIDE where the two judges disagree and as many where
    they agree, drawn with random.Random(0) from the rows whose case has the item."""
    sides = ([], [])
    for r in rows:
        if item in cases[r["case"]]["rubric"] and set(JUDGES) <= set(r["judges"]):
            sides[r["judges"]["vendor"]["items"][item] == r["judges"]["arbiter"]["items"][item]].append(r)
    rng = random.Random(0)
    return [r for side in sides for r in rng.sample(side, min(LABELS_PER_SIDE, len(side)))]


def label(outs, items, spec, path, read=input):
    """Ask the operator for a verdict on each sampled answer that path lacks, and append it to path.
    The operator sees the task, the answer and the rubric item, never the model, the arm or the
    judges. q stops the asking. Returns the lines of label_matches over all labels of path."""
    cases = {c["id"]: c for c in spec["cases"]}
    rows = [{**r, "source": out.name} for out in outs for r in read_rows(out / "results.jsonl")]
    done = {(l["source"], l["arm"], l["model"], l["case"], l["run"], l["item"])
            for l in (read_rows(path) if path.exists() else [])}
    todo = [(item, r) for item in items for r in label_sample(rows, item, cases)
            if (r["source"], r["arm"], r["model"], r["case"], r["run"], item) not in done]
    for count, (item, r) in enumerate(todo, 1):
        print(f"\n[{count}/{len(todo)}] {item}\n\n<task>\n{cases[r['case']]['input']}\n</task>\n\n"
              f"<text>\n{r['answer']}\n</text>\n\n{spec['rubric'][item]}")
        reply = ""
        while reply not in ("y", "n", "q"):
            reply = read("y, n or q: ").strip().lower()
        if reply == "q":
            break
        line = {**{k: r[k] for k in ("source", "arm", "model", "case", "run")}, "item": item, "label": reply == "y",
                "judges": {name: {"by": r["judges"][name]["by"], "verdict": r["judges"][name]["items"][item]}
                           for name in JUDGES}}
        with path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return label_matches(read_rows(path) if path.exists() else [])


def label_matches(labels):
    """One line per rubric item and judge model: how many labels its verdicts match."""
    tally = {}
    for l in labels:
        for judge in l["judges"].values():
            cell = tally.setdefault((l["item"], judge["by"]), [0, 0])
            cell[0] += judge["verdict"] == l["label"]
            cell[1] += 1
    return [f"{item:26} {by:28} matches {m} of {n} labels" for (item, by), (m, n) in sorted(tally.items())]


def model_spec(value):
    """A --model value of the operator, as RUNNER:MODEL."""
    runner, sep, model = value.partition(":")
    if runner not in RUNNERS or not sep or not model:
        raise argparse.ArgumentTypeError(f"{value!r} is not RUNNER:MODEL with RUNNER in {', '.join(RUNNERS)}")
    return value


def arm_text(value):
    """(name, skill text or None, gated) of an --arm value: none, current or the path of a skill
    file, with +gate at the end to run the Gate on each answer."""
    base, gated = (value[:-len(GATE_SUFFIX)], True) if value.endswith(GATE_SUFFIX) else (value, False)
    suffix = GATE_SUFFIX if gated else ""
    if base == "none":
        return "none" + suffix, None, gated
    path = SKILL_DIR / "SKILL.md" if base == "current" else pathlib.Path(base)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"{value} is not none, current or a file, with or without {GATE_SUFFIX}")
    return ("current" if base == "current" else path.stem) + suffix, path.read_text(encoding="utf-8"), gated


def marker_list(value):
    """(path, language) of a LANG=PATH argument."""
    lang, sep, path = value.partition("=")
    if not (lang and sep and path):
        raise argparse.ArgumentTypeError(f"{value} is not LANG=PATH")
    return pathlib.Path(path), lang


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    sub.add_parser("static")
    c = sub.add_parser("corpus")
    c.add_argument("marker_lists", nargs="*", type=marker_list, help="marker lists as LANG=PATH; the shipped ones when left out")
    c.add_argument("--folder", type=pathlib.Path, default=CORPUS, help="folder of the corpus files")
    b = sub.add_parser("behavioral")
    b.add_argument("--arm", action="append", type=arm_text,
                   help=f"none, current or a skill file, with {GATE_SUFFIX} at the end to run the Gate; repeat it")
    b.add_argument("--model", action="append", type=model_spec, help=f"RUNNER:MODEL; repeat it; default {' '.join(MODELS)}")
    b.add_argument("--judge", action="append", choices=tuple(JUDGES), help="judges to ask; default both")
    b.add_argument("--case", action="append", help="case ids to run; default all")
    b.add_argument("--runs", type=int, default=3)
    b.add_argument("--jobs", type=int, default=4, help="answers in flight at once")
    b.add_argument("--out", type=pathlib.Path, required=True, help="folder of results.jsonl")
    lb = sub.add_parser("label")
    lb.add_argument("out", nargs="+", type=pathlib.Path, help="folders of results.jsonl")
    lb.add_argument("--item", action="append", required=True, help="rubric item to label; repeat it")
    lb.add_argument("--labels", type=pathlib.Path, required=True, help="file of the labels, outside the repo")
    r = sub.add_parser("report")
    r.add_argument("out", nargs="+", type=pathlib.Path, help="folders of results.jsonl")
    r.add_argument("--base", default="current", help="arm that the others are compared with")
    r.add_argument("--aa", action="append", required=True,
                   help="A/A arm: the skill of the base run again under another name; repeat it")
    r.add_argument("--judge", choices=("both", *JUDGES), default="both",
                   help="judge whose verdicts count; both counts each verdict of the two judges as half")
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
        for family, hits, count, rate_ in corpus(markers.load(*(args.marker_lists or markers.LISTS)), args.folder):
            blocks = family["block"]
            bad = blocks and (rate_ is None or rate_ > BLOCK_LIMIT)
            over += bad
            shown = "-" if rate_ is None else f"{rate_:.2f}"
            print(f"{family['name']:26} {family['lang']:3} {hits:4} hits {count:6.0f} words {shown:>6} per 10,000"
                  + ("  block" if blocks else "") + ("  OVER THE LIMIT" if bad else ""))
        return 1 if over else 0

    spec = json.loads((EVALS / "cases.json").read_text(encoding="utf-8"))
    if args.mode == "label":
        unknown = set(args.item) - set(spec["rubric"])
        if unknown:
            ap.error(f"unknown rubric items: {' '.join(sorted(unknown))}")
        for line in label(args.out, args.item, spec, args.labels):
            print(line)
        return 0
    if args.mode == "report":
        rows = [row for out in args.out for row in read_rows(out / "results.jsonl")]
        if args.base in args.aa:
            ap.error(f"--aa {args.base} is the base arm")
        arms = {row["arm"] for row in rows}
        for arm in (args.base, *args.aa):
            if arm not in arms:
                ap.error(f"the arm {arm} has no rows")
        for problem in cell_problems(rows):
            ap.error(problem)
        if parser_parts.parts() is None:
            ap.error("the parser is not installed, so the parser metrics would be left out")
        return report(rows, spec, config.load(EVALS), args.base, args.aa, args.judge)

    # CI must never spend the tokens of the operator.
    if os.environ.get("CI"):
        ap.error("the Behavioral tests call models, so they do not run in CI")
    arms = args.arm or [arm_text("current")]
    if len({name for name, _, _ in arms}) < len(arms):
        ap.error("two arms have the same name")
    if args.case:
        unknown = set(args.case) - {c["id"] for c in spec["cases"]}
        if unknown:
            ap.error(f"unknown cases: {' '.join(sorted(unknown))}")
        spec["cases"] = [c for c in spec["cases"] if c["id"] in args.case]
    args.out.mkdir(parents=True, exist_ok=True)
    failed = behavioral(spec, arms, args.model or MODELS, args.runs, args.judge or list(JUDGES), args.out, args.jobs)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
