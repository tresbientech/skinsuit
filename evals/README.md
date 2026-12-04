# Evals

`run.py` has three modes, and `reading.py` runs the Reading test. Both need
Python 3.9 or later and nothing else.

## Static

```sh
python3 evals/run.py static
```

Seven checks from `static-checks.json` cover `SKILL.md`: the file, its
frontmatter in strict YAML, the main sections, the pointers to
`references/tells.md` and to the checker, and the limit of 150 lines. CI
runs this mode.

## Corpus

```sh
python3 evals/run.py corpus [LANG=PATH ...] [--folder DIR]
```

The files of `corpus/` have text that people wrote before language models
wrote prose. `SOURCES.md` lists their sources and licenses. The mode prints the
hits of each family per 10,000 words of its language. It exits 1 when a family
with `! Block: true` is over 1 hit per 10,000 words. To measure your own
families, give it your marker lists with their language, such as
`en=my-list.txt`. CI runs this mode.

## Behavioral

```sh
python3 evals/run.py behavioral --out DIR [--arm ARM ...] [--model RUNNER:MODEL ...]
python3 evals/run.py report DIR [DIR ...] --aa ARM [--aa ARM ...] [--base current] [--judge both|vendor|arbiter]
python3 evals/run.py label DIR [DIR ...] --item ITEM [--item ITEM ...] --labels FILE
```

An arm is one version of the skill: `none`, `current` or the path of a
skill file. Each model answers each case of `cases.json` once per arm and run,
with the arm before the case input. Every arm gets the line "You cannot run
commands or read files here." after the skill.

The cases W01 to W06 reuse situations from a session published by webchick at
https://webchick.tech/that-time-i-cyber-bullied-claude-into-blue-teaming.

For an arm with a name that ends in `+gate`, such as `current+gate`, this mode
also runs the Gate on each answer: every marker family, and the parser when English has the top
score.
When they find hits, the model gets its prompt, its answer and the hits in the
words of the hook, and the judges score its second answer. The row keeps the
first answer and the hits. The default models are two from codex, two
from vibe and two from claude: Opus and Haiku. Each runner gets a temporary
home with the credentials of the operator only, so that no `AGENTS.md`, skill
or hook of the operator reaches the answer. A CLI gets only the variables that
`ENV_NAMES` in `run.py` lists: the shell and the keys of the providers. Vibe
runs with `--enabled-tools none`, which turns off all its tools. Codex has no
flag for that, so its read-only sandbox stays. Claude runs with `--tools ""`
and keeps its real home for its credentials.

Two judges score each answer against the rubric items of its case:

- the vendor judge, a model from the other vendor: `mistral-large-4-0` for
  codex answers, and `gpt-6.2-sol` for vibe and claude answers
- the arbiter, a model from the third vendor: Opus through `claude -p` for
  codex and vibe answers, and `mistral-large-4-0` for claude answers

The judges see the task and the answer, but neither the model nor the arm.
`report` counts each verdict of the two judges as half of the item, so that
no single judge decides it. In rounds 1 to 8, Fable was the arbiter of claude
answers, so a report on those rounds counts Fable. `--judge vendor` or
`--judge arbiter` counts one judge for every answer.

Each row goes to `DIR/results.jsonl`. A row has the time of the answer, the
version line of the CLI that answered and the SHA-256 of the skill of its arm.
The claude models run by full id, such as `claude-opus-5-5`. The vibe models
run by the aliases in the `config.toml` of the operator.
An answer goes to `DIR/answers.jsonl`
before the judges run. A second call skips the rows that it finds in
`results.jsonl`, and for a row with a saved answer it runs the judges again
without asking the model.

`report` adds the checks that need no model:

- one metric per marker family of the language of the answer, named `marker:<lang>:<name>`
- the parser families, for answers in English, once the parser is installed
- the required facts and the forbidden words
- the caps of 25 words per sentence and 180 per block, for Written content

It prints the pass rate of each metric per arm and model, the change
against the base arm, and for each arm the rule and the model with the largest
fall. An A/A arm, given with `--aa`, runs the skill of the base arm again under
another name, such as `current-b`. The score of an arm on a model is its mean
pass rate over the metrics that every arm has on that model. A gap is the
score of the base minus the score of the arm. The gap has a sign, so that a
gain offsets a loss in the mean gap.

The margins are fixed before a run, as constants of `run.py`: 1.0 point on
the mean gap over the models and 3.0 on the gap of one model. Each gap
gets a 95% interval from a paired bootstrap. Each of its 1000 draws, from
`random.Random(0)`, picks the cases of a model with replacement, the same for
every arm of that model, then the runs of each picked case, per arm. A
candidate passes when the upper bound of its mean gap is at most 1.0 and every
upper bound of a model gap is at most 3.0. It fails when the lower bound of the
mean gap is over 1.0 or a lower bound of a model gap is over 3.0. Otherwise
the verdict is undecided. An A/A arm is not repeatable when a signed gap has an
interval wholly beyond a margin on either side of 0, undecided when an
interval crosses a margin, and passes when every interval stays within. Each line prints
the gaps with their intervals. `report` prints the margins and the verdicts on
all answers, then on the answers of each language of the case inputs that the
base and every A/A arm have. Only the result on all answers sets the exit
code: 0 when every candidate and every A/A arm passes, 1 otherwise. `report`
exits 2 when a cell (arm and model) lacks a case and run pair of another cell,
when a pair repeats, or when the parser is not installed.
It also prints the share of rubric items that get the same verdict from the
arbiter and from each vendor judge.

`label` picks 20 answers per rubric item from the folders, with
`random.Random(0)`: 10 answers with a disagreement of the two judges, and 10
answers with the same verdict from both.
For each answer, it prints the task, the answer and the rubric item, and reads
`y`, `n` or `q`. It never prints the model, the arm or the verdicts. It
appends each label to FILE with the verdicts of both judges, and skips the
labels that FILE already has, so that a second call resumes. Then it prints
the number of labels that each judge matches, per item. Keep FILE outside the repo.

The answers and verdicts of the eight rounds that trimmed `SKILL.md` are in
the dataset
[`tresbientech/skinsuit-behavioral-tests`](https://huggingface.co/datasets/tresbientech/skinsuit-behavioral-tests/tree/b78499d8638f9782e67cf129152f3789b8c7c2d2),
under CC BY 4.0. It also has the reviews of the method and the scripts of
`REPORT.md`. The commands below print the tables of round 6.

```sh
hf download tresbientech/skinsuit-behavioral-tests --repo-type dataset \
  --revision b78499d8638f9782e67cf129152f3789b8c7c2d2 --local-dir bt
python3 evals/run.py report bt/data/round6 --base final --aa final-b
```

The file [`REPORT.md`](REPORT.md) covers rounds 1 to 8 as exploratory work:
the evidence for the 316-word `SKILL.md`, the flaws of the method, and a round
that could test the claim.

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
