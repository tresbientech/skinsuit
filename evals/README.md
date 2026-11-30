# Evals

`run.py` has three modes, and `reading.py` runs the Reading test. Both need
Python 3.9 or later and nothing else.

## Static

```sh
python3 evals/run.py static
```

Eleven checks from `static-checks.json` cover `SKILL.md`: the file, its
frontmatter in strict YAML, the main sections, the pointers to
`references/surfaces.md` and to the checker, and the limit of 150 lines. CI
runs this mode.

## Corpus

```sh
python3 evals/run.py corpus [BANS_FILE ...]
```

The files of `corpus/` have text that people wrote before language models
wrote prose. `SOURCES.md` lists their sources and licenses. The mode prints the
hits of each family per 10,000 words of its language. It exits 1 when a family
with `block` set to true is over 1 hit per 10,000 words. Give it your own ban
files to measure your families. CI runs this mode.

## Behavioral

```sh
python3 evals/run.py behavioral [--model MODEL] [--out DIR]
```

Each case of `cases.json` sends `SKILL.md`, the files in `references/` and the
case input to `claude -p`. An answer passes when the bans of
`scripts/bans/` find nothing in it, when it has each fact of the case, and
when it has none of the forbidden words. `--out` saves the answers.

This mode spends the tokens of the operator. It exits with an error when the
`CI` variable is set, so a workflow cannot run it.

## Reading test

The Reading test measures the time that people take to find a fact in a reply,
and the share of right answers, with and without skinsuit.

```sh
python3 evals/reading.py build --out texts.json
python3 evals/reading.py run texts.json --out session.jsonl --reader ann --seed 0
python3 evals/reading.py run texts.json --out session.jsonl --reader bob --seed 1
python3 evals/reading.py report session.jsonl
```

`build` sends each task of `reading-tasks.json` to the claude CLI twice,
without the skill and with it. Like the behavioral mode, it spends tokens and refuses
to run in CI. `run` shows a reader one reply per task, and hides which arm it
is. Two seeds in a row show each task in opposite arms, so give each reader
the next seed. `report` prints the median time and the share of right answers
per arm, then per task.
