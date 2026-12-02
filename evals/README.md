# Evals

`run.py` has three modes, and `reading.py` runs the Reading test. Both need
Python 3.9 or later and nothing else.

## Static

```sh
python3 evals/run.py static
```

Eleven checks from `static-checks.json` cover `SKILL.md`: the file, its
frontmatter in strict YAML, the main sections, the pointers to
`references/tells.md` and to the checker, and the limit of 150 lines. CI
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
python3 evals/run.py behavioral --out DIR [--arm ARM ...] [--model RUNNER:MODEL ...]
python3 evals/run.py report DIR [DIR ...] --aa ARM [--aa ARM ...] [--base current] [--judge counted|vendor|arbiter]
```

An arm is one version of the skill: `none`, `current` or the path of a
skill file. Each model answers each case of `cases.json` once per arm and run,
with the arm before the case input.

The cases W01 to W06 reuse situations from a session published by webchick at
https://webchick.tech/that-time-i-cyber-bullied-claude-into-blue-teaming.

An arm whose name ends in `+gate`, such as `current+gate`, also runs the Gate
on each answer: the bans of its language, and the parser for an English answer.
When they find hits, the model gets its prompt, its answer and the hits in the
words of the hook, and the judges score its second answer. The row keeps the
first answer and the hits. The default models are two from codex, two
from vibe and two from claude: Opus and Haiku. Each runner gets a temporary
home with the credentials of the operator only, so that no `AGENTS.md`, skill
or hook of the operator reaches the answer.

Two judges score each answer against the rubric items of its case:

- the vendor judge, a model from the other vendor: `mistral-large-4-0` for
  codex answers, and `gpt-6.2-sol` for vibe and claude answers
- the arbiter, through `claude -p`: Opus for codex and vibe answers, and Fable
  for claude answers, because Opus answers too

The judges see the task and the answer, but neither the model nor the arm.
`report` counts the verdicts of one judge per runner, as `COUNTED` in `run.py`
lists them: the arbiter for codex and vibe answers, and the vendor judge for
claude answers. Opus agreed with the vendor judges on 90% of items. Fable
passed claude answers 13 points more often than the vendor judge, so its
verdicts do not count. `--judge vendor` or `--judge arbiter` counts one judge
for every answer.

Each row goes to `DIR/results.jsonl`. A second call skips the rows that it
finds there, so it retries the ones that failed.

`report` adds the checks that need no model:

- one metric per ban family of the language of the answer
- the parser families, for answers in English, once the parser is installed
- the required facts and the forbidden words
- the caps of 25 words per sentence and 180 per block, for Written content

It prints the pass rate of each metric per arm and model, and the change
against the base arm. An A/A arm, given with `--aa`, runs the skill of the base
arm again under another name, such as `current-b`. The score of an arm on a
model is its mean pass rate over the metrics that every arm has on that model.
A gap is the score of the base minus the score of the arm, at least 0.

The margins are fixed before a run, as constants of `run.py`: 1.0 point on
the mean gap over the models and 4.0 on the gap of one model. Any other arm
passes when its mean gap is at most 1.0 and its worst model gap is at most
4.0. The A/A arm must stay within the same margins. When it does not, `report`
prints that the run is not repeatable and exits 1. `report` prints the margins
and the gaps on all answers, then on the answers of each language of the case
inputs that the base and every A/A arm have. Only the result on all answers
sets the exit code: 1 when an arm fails, or when an A/A arm is over a margin.
It also prints the share of rubric items on which the arbiter and each vendor
judge give the same verdict.

The answers and verdicts of the four rounds that trimmed `SKILL.md` are in
the dataset
[tresbientech/skinsuit-behavioral-tests](https://huggingface.co/datasets/tresbientech/skinsuit-behavioral-tests/tree/89aafcb8eaad4cdc1f20368341f294007194c500),
under CC BY 4.0. `report` on its folders prints the tables of those rounds,
against the A/A arm `current-b`:

```sh
hf download tresbientech/skinsuit-behavioral-tests --repo-type dataset \
  --revision 89aafcb8eaad4cdc1f20368341f294007194c500 --local-dir bt
python3 evals/run.py report bt/data/round1 bt/data/r1claude bt/data/r2b bt/data/r2bclaude bt/data/round4 bt/data/r4claude \
  --aa current-b
```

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
