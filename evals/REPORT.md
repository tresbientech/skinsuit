# Behavioral tests of skinsuit, rounds 1 to 8

In December 2026, eight rounds of the Behavioral tests compared versions of
the skinsuit skill. Seven rounds ran on six models, and round 7 ran on opus
alone. Rounds 5 to 8 compared short lists of rules with the skill of 811
words. Since commit eb30ca8, `skills/skinsuit/SKILL.md` is a list of 316
words. This report has the evidence behind that choice and the limits of that
evidence.

The rounds are exploratory work. Each short list was tuned on the cases that
scored it, and the decision rule had little power. No short list passed the
rule. The data does not show that the 316-word list is as good as the 811-word
skill, and the 316-word text never ran in a complete round.

## Summary of the results

- Round 5, six models: the lists of 216 and 221 words scored 1.2 points below
  the 811-word skill on the mean. They failed 162 and 209 more checks, with
  intervals that exclude 0.
- Round 6, six models: a 251-word list scored 0.4 points above the 811-word
  skill on the mean. A byte copy of the 811-word skill scored 0.8 points above
  it, so both gaps are within the noise.
- Opus, rounds 5 to 7: every short list scored below both copies of the
  811-word skill. Against the mean of the two copies, the gap was +0.7 to +2.1
  points with the counted judges, and +2.3 to +4.2 with the other judge.

The owner shipped the 316-word list and accepted the loss on opus, for 495
fewer words (`docs/adr/0003-the-skill-is-a-short-list.md`).

## Terms

- Arm: one version of the skill text. Every answer of a round loads the text
  of one arm.
- Base: the arm that the others are compared with. In rounds 5 to 8 it is
  `final`, the 811-word skill.
- A/A arm: a byte copy of the base under another name. Its gap measures the
  noise between two arms with the same text.
- Score: the mean pass rate of an arm on a model, in percent (section
  "Metrics and score").
- Gap: the score of the base minus the score of the arm, in percentage points
  of the score. A positive gap is a loss.
- Shared answer: an answer of the arm and an answer of the base with the same
  model, case and run number.
- Digest: a short form of the rules, which the installed skill adds to the
  context of every chat turn (`README.md`).
- Gate: a check of each chat reply by the marker lists and the parser. It sends the
  hits back to the model (`README.md`, `evals/README.md`).

## Sources of the numbers

A path that starts with a folder of this repo, such as `evals/run.py`, is a
file of the repo at commit eb30ca8. The tag `eval-rounds-5-8` has every
commit that this report and the reviews cite. `dev` has the same changes
under other hashes, because they were rebased before the merge. Any other
path, such as
`data/round6/results.jsonl`, `reports/round6-report.txt` or
`analysis/sens.py`, is a file of the dataset
`tresbientech/skinsuit-behavioral-tests` on Hugging Face. Its folders are
`data/`, `arms/`, `reports/`, `reviews/` and `analysis/`, with `ledger.md` and
`manifest.json` at the root. No model ran for this report.

Each script in `analysis/` that reads rows takes a work folder as its first
argument. `analysis/link.py` builds that folder from the dataset. A script
that imports `evals/run.py` also takes a clone of the repo at eb30ca8. The
scripts read saved rows only. `analysis/MANIFEST.md` lists each table of this
report with the command that rebuilds it and the data files that it reads.

Two reviews of the method were written by models: one by Fable
(`reviews/review-method-fable.md`, with its scripts in
`reviews/fable-method/`) and one by gpt-6.2-sol
(`reviews/review-method-codex.md`). This report labels each of their claims as
the claim of a reviewer, with the check that was made on it. The same two
models reviewed a draft of this report (`reviews/review-report-fable.md`,
`reviews/review-report-codex.md`).

## The question of the rounds

Each session loads the skill, so each of its words costs input tokens. After
round 4, the skill had 811 words. Each section of the tested version had
lowered a metric when it was cut, and two lines came back untested (ADR
0002). The owner then accepted a small loss for a much shorter skill (issue
#4 of the repo on GitHub).

The question of rounds 5 to 8: does a list of rules of 216 to 316 words score
within fixed margins of the 811-word skill on the checks of the Behavioral
tests? The margins are 1.0 point on the mean gap over six models and 3.0
points on the gap of one model.

## How the rounds ran

### Cases

The cases are in `evals/cases.json`. Rounds 1 to 4 ran 17 cases, B01 to B17,
which the owner of skinsuit wrote. Rounds 5 to 8 added W01 to W06. They reuse
situations from a session that webchick published at
https://webchick.tech/that-time-i-cyber-bullied-claude-into-blue-teaming, with
the agreement of the author. All six concern one page of the Drupal docs on
security.

Of the 23 cases, 7 are chat tasks and 16 are tasks of written content. Two
cases, B09 and B13, are in French. Each case lists required facts, forbidden
words and rubric items from a set of 26. Eleven rubric items apply to fewer
than three cases, and five apply to one case (`analysis/claims.py`).

### Models and prompt

Six models answer each case: gpt-6.2-sol and gpt-6-luna through the codex CLI,
mistral-medium-3.5 and devstral-small through vibe, and opus and haiku through
claude (`MODELS` in `evals/run.py`). The claude models run as aliases, so no
row records their exact version.

Each answer is one turn: the text of the arm, the line "You cannot run
commands or read files here.", then the input of the case. Claude and vibe
run with no tools. Codex has no flag for that, so it runs with its read tools
in a read-only sandbox.
Each call runs in a new folder. Codex and vibe get a temporary home, and
claude runs in the real home of the operator, for its credentials
(`evals/README.md`). For an arm with a name that ends in `+gate`, the Gate
also runs on each answer, and the judges score the second answer.

### Judges

Two judges score each answer of rounds 5 to 8 against its rubric items. They
see the task and the answer, but neither the model nor the arm.

- The vendor judge comes from another vendor: mistral-large-4-0 for codex
  answers, gpt-6.2-sol for vibe and claude answers.
- The arbiter is opus for codex and vibe answers, and Fable for claude
  answers. Fable comes from the vendor of opus.

In rounds 2 to 4, the codex and vibe answers have the arbiter alone
(`analysis/grid.out`).

One judge counts per runner: opus for codex and vibe answers, gpt-6.2-sol for
claude answers (`COUNTED` in `evals/run.py`). Commit 03a85f5 set that choice
after rounds 1 to 4, from the agreement and pass rates of those rounds. On
claude answers, Fable passes 83 to 88% of items and gpt-6.2-sol 65 to 67%
(`reports/round5-report.txt`, `reports/round6-report.txt`, `reports/round7-report.txt`).

### Metrics and score

`report` in `evals/run.py` adds metrics that need no model:

- one metric per marker family of the language of the answer, as regular
  expressions
- four parser families on English answers, from spaCy
- the required facts and the forbidden words, as substrings
- the caps of 25 words per sentence and 180 per block, on written cases

Each rubric item of the counted judge adds one metric. In rounds 5 to 7, the
arms share 56 metrics on each model (`analysis/metric_count.py`).

The score of an arm on a model is its mean pass rate over the metrics that
every arm has on that model. Each metric weighs the same, whether it covers
one case or 23. The mean gap is the mean of the six model gaps.

### Decision rule

The rule was fixed before round 5, in decision D28 of issue #4. `final-b` is
the A/A arm. `report` computes a 95% interval for each gap with a paired
bootstrap of 1,000 draws. A draw picks the cases of a model with replacement,
then the runs of each picked case, per arm.

- PASS: the upper bound of the mean gap is at most 1.0, and every upper bound
  of a model gap is at most 3.0.
- FAIL: the lower bound of the mean gap is over 1.0, or a lower bound of a
  model gap is over 3.0.
- UNDECIDED: all other results.

The A/A arm passes when every interval is within the margins on both sides of
0. It gets NOT REPEATABLE when an interval is wholly outside a margin.
`report` exits 0 only when every arm passes.

### Limits of the bootstrap

gpt-6.2-sol raised the first three limits, and the code of `bootstrap` in
`evals/run.py` confirms each one:

- The cases are drawn anew for each model, although all models answer the
  same cases. On round 6, with one draw of cases for all models, the
  intervals are almost the same (`analysis/a_repro_round6.out`, a rerun of
  Fable's `a_repro.py`).
- The runs are drawn again inside each drawn case. Without that second draw,
  the SD of the mean gap of `orwell+caps` falls from 0.51 to 0.36 (same
  file).
- A metric with no answer in a draw is dropped from that draw. A case is
  absent from a draw of 23 cases with a chance of 0.36
  (`analysis/construct.py`), so a metric of one case is often dropped.
- W01 to W06 come from one session, yet the bootstrap draws them as six
  independent cases.

`report` also prints each language apart. An interim report of round 5, on
1,383 of 3,312 rows, printed A/A NOT REPEATABLE on French answers: a mean gap
of +3.3 on 2 shared answers (`reports/interim5.txt`).

## History of rounds 1 to 8

Rounds 1 to 4 ran 17 cases, 3 runs each, and judged an arm by drops: a pooled
one-sided Fisher's exact test per metric at p < 0.05 against the skill of
1,241 words, `current`
(`docs/adr/0002-the-skill-keeps-what-the-tests-measured.md`). Rounds 5 to 8
ran 23 cases, 6 runs each, with the rule of the section "Decision rule". Word
counts are those of `wc -w` on the arm files, with the frontmatter.

`current` ran in round 1 alone, and its A/A arm `current-b` ran apart from
the other arms of round 2. Rounds 2 to 4 had no base arm in the same run
(`analysis/grid.out`).

Sources: `analysis/grid.out` for the answers and models,
`reports/round2-summary.txt` for the drops of round 2, ADR 0002 for rounds 3 and 4,
`analysis/r1none.py` for round 1, the reports of rounds 5 to 7, and
`ledger.md` for each choice.

### Rounds and choices

| Round | Models | Answers | Arms | Result | Choice after the round |
|---|---|---|---|---|---|
| 1 | 6 | 1,224 | `none`, `current` (1,241 words), `basic` (113), `basic-list` (969) | `none` loses 4.8 points against `current` | Keep a skill, and test cuts of it |
| 2 | 6 | 5,198 | 10 cuts of one section each, the Digest alone, 4 rewrites, `current+gate`, A/A `current-b` | rewrites 3 to 6 drops, cuts 0 to 2, `current-b` 0 | Cut the sections with no drop |
| 3 | 6 | 1,224 | `cut` (489), `cut+chat` (580), `orwell-core` (496), `cut+gate` | drops on the answer first, `that` and the first person | Cut four sections, keep the chat rules |
| 4 | 6 | 306 | `final` (761) | no drop | Ship `final` with two untested lines: 811 words |
| 5 | 6 | 3,312 | `final` (811), `final-b`, `orwell+gains` (216), `simple+gains` (221) | no PASS; `simple+gains` FAILs on W01 to W06 | Drop `simple+gains`; add the sentence cap and lists for sets |
| 6 | 6 | 2,484 | `final`, `final-b`, `orwell+caps` (251) | UNDECIDED, mean gap -0.4; opus gap +1.9 | Add four lines for the losses on opus |
| 7 | 1, opus | 414 | `final`, `final-b`, `orwell+opus` (301) | UNDECIDED, gap +0.7 against `final`, +3.1 against `final-b` | Add the 11 verbs of the 811-word skill |
| 8 | 6 | 1,097 of 2,484 | `final`, `final-b`, `orwell+verbs` (316) | stopped, no verdict | Ship `orwell+verbs` as `SKILL.md`, with no claim |

### What changed between rounds

The method changed between rounds, often after a result was known. The
reviewer gpt-6.2-sol listed these changes, and the ledger and the commits of
the repo confirm each one (`ledger.md`, `git log`):

- The rule went from Fisher drops to limits from the A/A arm, then to fixed
  margins, then to bootstrap bounds (commits b7dccf3, b489100, e39adb8).
- The runs went from 3 to 6, after the A/A gaps of rounds 1 to 4.
- The base went from `current` to `final`, the skill that shipped at the time.
- The margin per model stayed at 3.0 because 4.0 would have passed
  `orwell-core`, at 3.7.
- The counted judge per runner was set after rounds 1 to 4 (commit 03a85f5).
- W01 to W06 entered in round 5, and rounds 6 to 8 tuned the arms on them.

Round 8 started with all six models and stopped at 1,097 of 2,484 scored
rows, when the owner dropped the claim. Its arms have 351, 365 and 381 answers, so
`report` cannot score it.

## Results of rounds 5 to 7

No short list passed the rule, and `final-b`, the A/A arm, was UNDECIDED in
each round. Each gap is against `final`. Each interval is the 95% interval of
`report`.

| Round | Arm | Words | Mean gap | Opus gap | Highest upper bound of a model gap | Verdict |
|---|---|---|---|---|---|---|
| 5 | `final-b` | 811 | +0.5 [-0.5, +1.4] | +0.8 [-1.2, +2.9] | +5.2, haiku | A/A UNDECIDED |
| 5 | `orwell+gains` | 216 | +1.2 [+0.0, +2.3] | +1.2 [-2.2, +4.3] | +4.6, gpt-6.2-sol | UNDECIDED |
| 5 | `simple+gains` | 221 | +1.2 [+0.2, +2.5] | +2.3 [-1.0, +5.9] | +5.9, opus | UNDECIDED |
| 6 | `final-b` | 811 | -0.8 [-1.5, +0.4] | -0.4 [-2.7, +2.4] | +2.4, opus | A/A UNDECIDED |
| 6 | `orwell+caps` | 251 | -0.4 [-1.3, +0.7] | +1.9 [-0.6, +4.6] | +4.6, opus | UNDECIDED |
| 7 | `final-b` | 811 | -2.4 [-4.5, +0.6] | -2.4 [-4.5, +0.6] | +0.6, opus | A/A UNDECIDED |
| 7 | `orwell+opus` | 301 | +0.7 [-2.1, +3.4] | +0.7 [-2.1, +3.4] | +3.4, opus | UNDECIDED |

Sources: `reports/round5-report.txt`, `reports/round6-report.txt`, `reports/round7-report.txt`, the
output of `python3 evals/run.py report DIR --base final --aa final-b`. Round 7
ran on opus alone, so its mean gap is its opus gap.

On French answers alone, `report` printed `orwell+opus` as PASS in round 7, on
12 answers (`reports/round7-report.txt`). `report` prints that block for information,
and no verdict uses it.

## Results on opus

Opus is the main model of the owner (ADR 0003). In round 7, `final` scored
2.4 points below `final-b` on opus. So a gap against `final` alone, such as
+0.7, understates the loss. The table gives each opus gap against both copies
of the 811-word skill and against their mean.

| Round | Arm | Judge | Against `final` | Against `final-b` | Against their mean |
|---|---|---|---|---|---|
| 5 | `orwell+gains` | counted | +1.2 | +0.3 | +0.7 |
| 5 | `orwell+gains` | arbiter | +2.5 | +2.8 | +2.7 |
| 5 | `simple+gains` | counted | +2.3 | +1.5 | +1.9 |
| 5 | `simple+gains` | arbiter | +3.0 | +3.4 | +3.2 |
| 6 | `orwell+caps` | counted | +1.9 | +2.3 | +2.1 |
| 6 | `orwell+caps` | arbiter | +4.5 | +3.9 | +4.2 |
| 7 | `orwell+opus` | counted | +0.7 | +3.1 | +1.9 |
| 7 | `orwell+opus` | arbiter | +1.8 | +2.9 | +2.3 |

Source: `analysis/opus.out`. The counted judge of opus answers is
gpt-6.2-sol, and the arbiter is Fable. With the arbiter in round 6, the opus
gap of `orwell+caps` is +4.5 [+1.8, +6.8] (`analysis/sens-round6.out`).
That interval excludes 0, and its upper bound exceeds the margin of 3.0.

### Failed checks and the first person on opus

Each arm has 138 opus answers per round. With the counted judges, the opus
answers of each arm failed these checks:

| Round | `final` | `final-b` | Short list |
|---|---|---|---|
| 5 | 326 | 334 | `orwell+gains` 371, `simple+gains` 408 |
| 6 | 303 | 320 | `orwell+caps` 361 |
| 7 | 339 | 314 | `orwell+opus` 356 |

The item `first-person` of the judges applies to 30 opus answers per arm and
round.
Both judges give the same counts of passes:

| Round | `final` | `final-b` | Short list |
|---|---|---|---|
| 5 | 26 | 27 | `orwell+gains` 16, `simple+gains` 16 |
| 6 | 28 | 27 | `orwell+caps` 16 |
| 7 | 29 | 27 | `orwell+opus` 29 |

Source: `analysis/opus.out`. Round 7 added four lines from the 811-word
skill, and `first-person` rose from 16 to 29 passes. The gap against the mean
of the two copies went from +2.1 in round 6 to +1.9 in round 7.

## Results on the W cases and on the B cases

`report` printed rounds 5 and 6 apart on B01 to B17 and on W01 to W06. These
splits are exploratory: the W cases come from one session, and the split was
not planned before round 5.

- On the W cases, `simple+gains` FAILs: mean gap +2.4 [+1.0, +4.4], opus
  +6.6 [+1.6, +13.9] (`reports/round5-new.txt`).
- On the W cases, `orwell+gains` has a gap of +4.9 [+0.8, +7.8] on
  gpt-6.2-sol (`reports/round5-new.txt`).
- On the B cases, `simple+gains` is UNDECIDED at +1.1 [-0.2, +2.0]
  (`reports/round5-old.txt`).
- `orwell+caps` has a mean gap of -0.1 on the B cases and -0.7 on the W cases
  (`reports/round6-old.txt`, `reports/round6-new.txt`).

## Largest fall of one metric

`report` prints, for each arm, the metric and the model with the largest fall
against `final`:

- `orwell+gains`, round 5: the rubric item `comment-adds` on opus, from 50% to
  0%
- `simple+gains`, round 5: `hypothesis-labelled` on devstral-small, from 94%
  to 44%
- `orwell+caps`, round 6: `warning-first` on gpt-6.2-sol, from 58% to 17%
- `orwell+opus`, round 7: `comment-adds` on opus, from 33% to 0%
- `final-b`, round 5: `no-comment-needed` on haiku, from 83% to 17%

Sources: `reports/round5-report.txt`, `reports/round6-report.txt`, `reports/round7-report.txt`.

`comment-adds` and `no-comment-needed` come from one case, so each cell has 6
answers. The byte copy fell 66 points on such an item. So a fall on an item
of one case, on one model, can come from noise alone. One extreme of one A/A
arm sets no limit on the noise, though (gpt-6.2-sol).

Two falls on opus recur in every round, on items of many answers. With the
counted judges, `first-person` fell to 16 of 30 in rounds 5 and 6 (section
"Results on opus"). The metric `inanimate-subject` of the parser passed 88 to
90 of 126 answers with each short list, and 98 to 108 with the two copies (Fable;
`analysis/opus.out`).

## Partial data of round 8

Round 8 ran the text that ships, `orwell+verbs`, and stopped at 1,097 of 2,484
answers. On the 153 answers that it shares with `final`, `orwell+verbs` failed
263 checks and `final` 278. On its 151 shared answers, `final-b` failed 252
and `final` 263 (`analysis/sens-round8.out`).

The two comparisons use different sets of shared answers. Each covers about
150 of the 828 planned answers of an arm, too few for a verdict.

## Sensitivity of the results to each flaw

The tables below score rounds 5, 6 and 7 again, each arm against `final`, with
five measures. They use the saved rows and `aa_check` and `bootstrap` of
`evals/run.py` at eb30ca8 (`analysis/sens.py`). Measure 1 prints the same
gaps as the report of each round.

### The five measures

1. Counted judges: the score of `report`.
2. Arbiter: the same score with the arbiter counted for every answer, as
   `--judge arbiter`. On codex and vibe answers it is already the counted
   judge, so only claude answers change.
3. Failed checks: the count of failed metrics over the shared answers. Each
   check weighs 1. The interval comes from
   1,000 draws of the cases, with seed 0.
4. Facts on word boundaries: the facts check with a word boundary at each end
   of a fact that starts or ends with a letter or a digit.
5. Fewer metrics: the score without the metrics that both arms pass at 97% or
   more over all models, and without the 11 rubric items of fewer than three
   cases.

`final-b`, the A/A arm, appears in each table, so that each gap of a candidate
can be compared with the noise.

### Round 5, all six models

| Measure | Arm | Mean gap | Opus gap | Highest upper bound of a model gap | Verdict |
|---|---|---|---|---|---|
| 1. Counted judges | `final-b` | +0.5 [-0.5, +1.4] | +0.8 [-1.2, +2.9] | +5.2 | UNDECIDED |
| 1. Counted judges | `orwell+gains` | +1.2 [+0.0, +2.3] | +1.2 [-2.2, +4.3] | +4.6 | UNDECIDED |
| 1. Counted judges | `simple+gains` | +1.2 [+0.2, +2.5] | +2.3 [-1.0, +5.9] | +5.9 | UNDECIDED |
| 2. Arbiter | `final-b` | +0.1 [-0.8, +1.0] | -0.3 [-2.0, +1.3] | +3.8 | UNDECIDED |
| 2. Arbiter | `orwell+gains` | +1.2 [-0.1, +2.3] | +2.5 [-1.2, +5.6] | +5.6 | UNDECIDED |
| 2. Arbiter | `simple+gains` | +1.6 [+0.3, +2.5] | +3.0 [-0.1, +6.0] | +6.0 | UNDECIDED |
| 4. Facts on word boundaries | `final-b` | +0.5 [-0.5, +1.4] | +0.8 [-1.2, +2.9] | +5.2 | UNDECIDED |
| 4. Facts on word boundaries | `orwell+gains` | +1.2 [+0.1, +2.3] | +1.2 [-2.2, +4.3] | +4.6 | UNDECIDED |
| 4. Facts on word boundaries | `simple+gains` | +1.2 [+0.2, +2.5] | +2.3 [-1.0, +5.9] | +5.9 | UNDECIDED |
| 5. Fewer metrics | `final-b` | +0.7 [-0.8, +2.2] | +0.5 [-3.5, +4.5] | +7.3 | UNDECIDED |
| 5. Fewer metrics | `orwell+gains` | +2.1 [+0.2, +3.8] | +2.6 [-3.3, +8.6] | +8.6 | UNDECIDED |
| 5. Fewer metrics | `simple+gains` | +2.7 [+0.5, +4.8] | +6.4 [-1.4, +13.3] | +13.3 | UNDECIDED |

| Measure 3, round 5 | Shared answers | Failed checks of `final` | Failed checks of the arm | Arm minus `final` |
|---|---|---|---|---|
| `final-b` | 828 | 1,543 of 21,444 | 1,563 of 21,436 | +20 [-46, +87] |
| `orwell+gains` | 828 | 1,543 of 21,444 | 1,705 of 21,432 | +162 [+52, +279] |
| `simple+gains` | 828 | 1,543 of 21,444 | 1,752 of 21,440 | +209 [+101, +319] |

Source: `analysis/sens-round5.out`.

### Round 6, all six models

| Measure | Arm | Mean gap | Opus gap | Highest upper bound of a model gap | Verdict |
|---|---|---|---|---|---|
| 1. Counted judges | `final-b` | -0.8 [-1.5, +0.4] | -0.4 [-2.7, +2.4] | +2.4 | UNDECIDED |
| 1. Counted judges | `orwell+caps` | -0.4 [-1.3, +0.7] | +1.9 [-0.6, +4.6] | +4.6 | UNDECIDED |
| 2. Arbiter | `final-b` | -0.4 [-1.2, +0.5] | +0.6 [-1.1, +2.8] | +2.8 | UNDECIDED |
| 2. Arbiter | `orwell+caps` | +0.4 [-0.7, +1.4] | +4.5 [+1.8, +6.8] | +6.8 | UNDECIDED |
| 4. Facts on word boundaries | `final-b` | -0.8 [-1.5, +0.4] | -0.4 [-2.7, +2.4] | +2.4 | UNDECIDED |
| 4. Facts on word boundaries | `orwell+caps` | -0.4 [-1.3, +0.8] | +1.9 [-0.6, +4.6] | +4.6 | UNDECIDED |
| 5. Fewer metrics | `final-b` | +0.3 [-1.4, +1.9] | +1.9 [-2.9, +6.3] | +6.6 | UNDECIDED |
| 5. Fewer metrics | `orwell+caps` | -0.1 [-1.8, +1.7] | +4.9 [+0.3, +9.9] | +9.9 | UNDECIDED |

| Measure 3, round 6 | Shared answers | Failed checks of `final` | Failed checks of the arm | Arm minus `final` |
|---|---|---|---|---|
| `final-b` | 828 | 1,546 of 21,436 | 1,524 of 21,440 | -22 [-87, +56] |
| `orwell+caps` | 828 | 1,546 of 21,436 | 1,529 of 21,448 | -17 [-129, +103] |

Source: `analysis/sens-round6.out`.

### Round 7, opus only

| Measure | Arm | Gap | Verdict |
|---|---|---|---|
| 1. Counted judges | `final-b` | -2.4 [-4.5, +0.6] | UNDECIDED |
| 1. Counted judges | `orwell+opus` | +0.7 [-2.1, +3.4] | UNDECIDED |
| 2. Arbiter | `final-b` | -1.2 [-3.4, +1.0] | UNDECIDED |
| 2. Arbiter | `orwell+opus` | +1.8 [-1.1, +4.1] | UNDECIDED |
| 4. Facts on word boundaries | `final-b` | -2.4 [-4.5, +0.6] | UNDECIDED |
| 4. Facts on word boundaries | `orwell+opus` | +0.7 [-2.1, +3.4] | UNDECIDED |
| 5. Fewer metrics | `final-b` | -1.9 [-6.3, +2.4] | UNDECIDED |
| 5. Fewer metrics | `orwell+opus` | +1.9 [-2.7, +6.7] | UNDECIDED |

| Measure 3, round 7 | Shared answers | Failed checks of `final` | Failed checks of the arm | Arm minus `final` |
|---|---|---|---|---|
| `final-b` | 138 | 339 of 3,570 | 314 of 3,574 | -25 [-62, +10] |
| `orwell+opus` | 138 | 339 of 3,570 | 356 of 3,570 | +17 [-27, +66] |

Source: `analysis/sens-round7.out`.

### How much each flaw moves the result

- The judge moves the most. With the arbiter, the opus gap grows by 0.7 to 2.6
  points for each short list. The A/A gap on opus stays within 1.2 points of
  0.
- The counts of failed checks differ between rounds. In round 5, the two short
  lists failed 162 and 209 more checks than `final`, and both intervals
  exclude 0. In round 6, `orwell+caps` failed 17 fewer checks than `final`,
  and the byte copy 22 fewer. In round 7, `orwell+opus` failed 17 more, and
  the byte copy 25 fewer. In rounds 6 and 7, 0 is in each interval.
- Fewer metrics widen every interval. They raise the mean gaps of the round 5
  lists from +1.2 to +2.1 and +2.7. The opus gap of `orwell+caps` grows to
  +4.9, and that of the A/A arm to +1.9.

### Facts on word boundaries

With word boundaries, no mean gap changes by more than 0.1. They change 235
facts results in round 5, 177 in round 6 and 18 in round 7
(`analysis/sens-round5.out` to `sens-round7.out`).

- All 108 answers of B04 in round 6 write `content types`, which fails a
  boundary after `content type`. B04 changes alike in every arm.
- On W04, `orwell+gains` changes 19 results and `orwell+caps` 17. The other
  arms change 8 to 10. On boundaries, a longer word that starts with `block`
  fails the fact `block`.
- In round 5, the 4 answers of B14 that change write `20s`, a right answer. No
  answer of rounds 5 to 7 passes B14 through a number such as `200`.

## Threats to validity, by rank

The rank orders the threats by how far each one could move the conclusion.
Fable and gpt-6.2-sol reviewed the method in separate sessions. Each threat
states the reviewers that raised it.

### 1. The arms were tuned on the cases that scored them

Both reviewers raise this flaw: gpt-6.2-sol first, Fable third. Rounds 6, 7
and 8 each added lines for the metrics that fell in the round before, on the
same 23 cases. The rule, the runs, the base and the counted judge also changed
after results were known (section "What changed between rounds"). Each round
was one more try at a PASS.

Check: the ledger records each choice, and `diff` on the arm files
`arms/orwell+gains.md`, `arms/orwell+caps.md`, `arms/orwell+opus.md` and
`arms/orwell+verbs.md` prints the added lines. A gap measured on the
cases that guided the edits is likely to be smaller than the gap on new cases.
The size of that bias is unknown, and no table of this report can measure it.

### 2. The rule had little power

Fable pooled the answers of `final` and `final-b` of round 5. Fable then split
them into two random halves, 200 times, and applied the rule to each split. By
Fable's count, a byte copy got PASS in 23% of the splits.

The share depends on the draws argument of `reviews/fable-method/c_null.py`. With 300
draws per split, a rerun prints 45 of 200, the figure of Fable. With 500 or
1,000 draws, it prints 35 of 200, or 17%. One random generator drives the
splits and the draws. So the draws argument changes the splits too
(gpt-6.2-sol). Sources: `analysis/c_null_r5_draws300.out`,
`c_null_r5_draws1000.out`, `reviews/fable-report/c_null_r5_draws500.out`.

So the share is 17 to 23%. With 200 splits, each share has a standard error
of about 3 points. These splits test the rule of a candidate. They leave out
the A/A part of the rule.

gpt-6.2-sol estimated 14% from a normal model. With a normal model and
independent bounds, the share is 8% (`analysis/power.py`). That model
treats the mean gap as independent of the model gaps, although it is their
mean. Under each estimate, an arm as good as the base most often gets
UNDECIDED.

### 3. The margin per model is close to the whole effect of the skill

In round 1, the answers of `none`, the arm with no skill, scored 3.3 to 9.3
points per model below those of the skill of 1,241 words
(`analysis/r1none.py`). So the margin of 3.0 per model is close to the
whole effect of the skill on four of six models. The margin of 1.0 on the mean
is 21% of the mean loss of `none`, 4.8 points.

### 4. The choice of judge moves the loss on opus

On claude answers, the counted judge is gpt-6.2-sol, and the arbiter is Fable.
Fable passes 83 to 88% of items, gpt-6.2-sol 65 to 67%. Fable comes from the
vendor of opus, so the opus gap of +4.5 comes from a judge of that vendor
(both reviewers). With the arbiter counted, the opus gap of `orwell+caps` in
round 6 goes from +1.9 to +4.5. That of `orwell+opus` in round 7 goes from
+0.7 to +1.8 (measure 2 of the section "Sensitivity of the results to each
flaw").

The two judges agree on 81% of items on claude answers in rounds 5 and 6, with
a kappa of 0.52. Over all answers of those rounds, eight of 26 items have a
kappa under 0.4, such as `hypothesis-labelled` at 0.03 and `facts-kept` at
0.06. A rerun of Fable's `d_judges.py` prints the same output as Fable's
(`analysis/d_judges.out`). Fable counted nine items under 0.4; the
ninth, `whole-sentences`, has a kappa of 0.402. No person labelled an answer,
so the right judge is unknown.

### 5. The checks measure the rules imperfectly

The reviewers found these flaws, and the cited file confirms each one:

- The facts check matches substrings, so `200` passes the required fact `20`
  of case B14 (gpt-6.2-sol). A call of `checks` in `evals/run.py` on "The
  limit is 200 seconds." passes the facts check (`analysis/claims.py`).
- A valid paraphrase can fail a fact. B16 requires the word `idempotent`,
  with no other wording (gpt-6.2-sol; `evals/cases.json`).
- The caps differ from the rule (gpt-6.2-sol). Under the rule, each list is a
  block of its own, but `checks` groups blocks by heading. It also splits
  sentences at each line break (`evals/run.py`, `references/writing.md`).
- Some rubric items pass when their object is absent. On `heading-topic`, the
  judge must answer true for a text with no headings (gpt-6.2-sol;
  `evals/cases.json`).
- Round 8 added the verbs `promise`, `ask`, `name`, `tell`, `hold`, `keep`,
  `carry` and `give` to the arm. Each is in the word list of the metric
  `inanimate-subject` (both reviewers; `scripts/readability.py`).
- No judge scored an answer twice, so the noise of a judge is unknown (Fable).
  Each row has one verdict per judge.

### 6. The score weighs each metric the same

- A rubric item of one case has 6 answers per model and arm, and weighs as
  much as the facts check, with 138. Five items come from one case.
- The two French cases are 2 of 23 cases, but they carry about 16% of the
  score of each model, through the marker families of French (Fable;
  `analysis/construct.out`).
- About half of the metrics are at 97% or more in both arms: 25 or 26 of 56 in
  each comparison of rounds 5 to 7 (`analysis/sens-round5.out` to
  `sens-round7.out`). They add almost nothing to a gap, yet they count in the
  divisor of the mean.
- Some items are constant. `no-old-version` is at 0% and `change-and-test` at
  100% in every arm of rounds 5 to 7 (Fable; `analysis/construct.out`).
- Gains offset losses in the mean. A fall of 50 points on one item of 56 costs
  0.89 points (gpt-6.2-sol; 50 / 56 = 0.89).

Measures 4 and 5 of the section "Sensitivity of the results to each flaw"
measure the effect of the substring match, the items of few cases and the
metrics at the ceiling.

### 7. One author wrote most cases, and the W cases form one cluster

The owner of skinsuit wrote B01 to B17, the rubric and the skill. W01 to W06
come from one session on one Drupal page, so they act as one cluster, not six
cases (Fable). The bootstrap still draws them as six cases. Two cases are in
French, too few for a result in French. Rounds 6 to 8 tuned the arms on the W
cases after round 5 scored them.

### 8. The text that ships never ran in a full round

`SKILL.md` at eb30ca8 has the same bytes as `arms/orwell+verbs.md`
(`analysis/claims.py`). Two later commits changed lines outside the Digest.
"the steps of a rewrite" became "the rule for a rewrite", because
`references/writing.md` has no steps. The title "Write text that people read
with little effort" became "Write text that is easy to read", which has one
reading. A third commit added a clause to the first rule of the Digest: "Use
a positive word in place of `not`", from Clark and Chase 1972. It also put the
grammar terms of the list in plain words: "Use the first person" became "Write
`I` or `we`", and "Keep the optional `that`" became "Write `that` even where
you could leave it out". The list grew from 316 to 341 words. No round tested
these changes. Round 8 stopped at 1,097 of 2,484 answers. Its
predecessor of 301 words ran in full on opus alone, in round 7. On the other
five models, the last full round ran the 251-word list of round 6.

### 9. Repeated answers make the runs less than six draws

In round 5, 139 of the 552 answers of devstral-small and 49 of the 552 of
gpt-6-luna repeat an earlier run of the same arm and case, byte for byte
(`analysis/claims.py`). Fable reported the count for devstral-small. These
cells have fewer distinct answers than runs, so they have fewer than six
independent draws, and the answers vary less than the runs suggest.

### 10. The rows lack versions, and isolation has gaps

A row has no model id, CLI version, time or hash of the skill (both
reviewers). Claude runs in the real home of the operator, and codex runs with
its read tools in a read-only sandbox (`evals/README.md`). Fable searched the
5,796 answers of rounds 5 and 6 for traces of the rules of the operator and
found none. A rerun of Fable's `e_leaks.py` prints the same output
(`analysis/e_leaks.out`).

The footer "Generated by Mistral Vibe" is in 31 vibe answers. So the CLI adds
text to some answers. The footer does not show the prompt that caused it.

Without versions, drift between rounds cannot be told apart from noise. In
rounds 5 and 6, the same skill scored 85.0 to 85.8 on the mean over models.
Across the two rounds, its model gaps have an SD of 1.00, against 0.97 within
one round (`analysis/f_between.out`, a rerun of Fable's `f_between.py`).
These figures neither show nor exclude drift.

### 11. One turn without tools is not a session

Each answer is one turn, with the skill pasted before the task and no tools. A
real session is long, loads the Digest, and can read `references/writing.md`
and run the checker. The test measures none of that (both reviewers).

### 12. The check of complete cells misses a whole model or case

`cell_problems` in `evals/run.py` returns an empty list for an arm that lacks
one whole model and one whole case (gpt-6.2-sol; rerun in
`analysis/claims.py`). Rounds 5 to 7 have every cell: 23 cases, 6 runs and
the planned models for each arm (`analysis/grid.out`). So the flaw affects
later rounds, not these results.

## What the data shows

The scope of these results is the checks of the Behavioral tests, on 17 to 23
cases, in one turn without tools:

- A skill changes the scores. In round 1, the arm with no skill scored 4.8
  points [+2.6, +6.1] below the skill of 1,241 words on the mean
  (`analysis/r1none.py`).
- In round 5, the lists of 216 and 221 words scored 1.2 points each below the
  811-word skill on the mean over six models, and the byte copy 0.5. They also
  failed 162 and 209 more checks than the 811-word skill, of about 21,440,
  with intervals that exclude 0 (`analysis/sens-round5.out`).
- In round 6, the 251-word list had a mean gap of -0.4, and the byte copy
  -0.8. It failed 1,529 checks, the 811-word skill 1,546 and the byte copy
  1,524 (`analysis/sens-round6.out`).
- On opus, every short list scored below both copies of the 811-word skill in
  every round. Against their mean, the gaps were +0.7 to +2.1 points with the
  counted judges and +2.3 to +4.2 with the arbiter (`analysis/opus.out`).
- No measure of this report changes the verdict of a candidate on all
  answers.

## What the data does not show

- It does not show that any short list is as good as the 811-word skill. No
  list passed the rule, the rule had little power, and the lists were tuned on
  the cases that scored them.
- It has no verdict per model. Each interval of a model gap spans about 4 to
  7 points, wider than the margin of 3.0. The model gaps are in the tables, as
  estimates.
- It does not measure the quality of an answer for a person. No person rated
  an answer, and the judges disagree on claude answers.
- Two cases are in French, too few for a result in French.
- It does not cover the 316-word list on all six models, since round 8
  stopped.
- It does not cover long sessions, tools, the Digest or the reference files.

## The decision of the owner

The owner shipped the 316-word list and accepted the loss on opus, for 495
fewer words (`docs/adr/0003-the-skill-is-a-short-list.md`). The ADR has this
evidence:

- On all six models, round 6 found no loss beyond the noise. The 251-word
  list failed 1,529 checks, the 811-word skill 1,546 and the byte copy 1,524.
- On opus, the short lists scored about 2 points below the mean of the two
  811-word arms: +2.1 in round 6 and +1.9 in round 7.
- In round 7, four lines copied from the 811-word skill raised `first-person`
  on opus from 16 to 29 passes of 30.

The 316-word text itself has no complete round, so the choice rests on its
predecessors.

## Two rounds that could test the claim

The two reviews each proposed a round, and neither ran. Both designs fix in
writing, before the first answer, the arm files, `cases.json`, `evals/run.py`,
the metric list, the margins, the judges, the runs, the seeds and the rule
for a failed row, each with a sha256. Each row records the resolved model id,
the CLI version and the time. UNDECIDED then reads as "not supported", and no
second round runs on the same cases.

Each cost below is an estimate at the prices per call of `analysis/cost_all.py`
(`analysis/cost_design.py`). Each price comes from one measured call per
model and role.

### The design of Fable

- Arms: `final` as the base, `final-b` as the A/A arm, `orwell+verbs` (the
  `SKILL.md` of eb30ca8), and `none` as a control that must FAIL.
- Cases: 20 new English cases by a writer who has not seen the results, from
  8 or more public sources with a license that allows reuse. Each rubric item
  appears in three cases or in none.
- Runs: 12 per arm, model and case, and 6 for `none`: 5,040 answers in one
  shuffled round, on the six models of `MODELS`.
- Judges: two judges from the other vendors on each answer, with
  mistral-large-4-0 added for claude answers. An item passes when both judges
  pass it. Two people label 60 answers of rounds 1 to 8 first, to calibrate
  the judges.
- Primary metric: the mean over the six models of the gap of the score of
  `run.py`, on the frozen metric list.
- Rule: PASS when the upper bound of the mean gap is at most 1.0, `none`
  FAILs, and the interval of `final-b` includes 0. Model gaps are printed,
  with no claim per model.
- Analysis: the bootstrap of `run.py` with 10,000 draws and seed 0.

### Power and cost of the design of Fable

Fable split the runs of `final` and `final-b` of rounds 5 and 6 into two arms
of 12 runs on 20 of the cases, 200 times. The upper bound of the mean gap
stays within 1.0 in 89% of splits with 300 draws per split, and in 85% with
1,000 draws (`analysis/c_null_20x12_draws300.out`,
`c_null_20x12_draws1000.out`).

These splits cover the bound on the mean alone. They omit the conditions on
`none` and on `final-b`, and the control with 6 runs (gpt-6.2-sol). They also
reuse the old cases, so the spread between new cases is missing from them.
Fable estimates that a true loss of 0.3 points passes in about half of the
tries. This report did not check that estimate.

Estimated cost: $293 to $338, and $335 to $386 with `none` at 12 runs. ADR
0003 rounds that span to about $290 to $390.

### The design of gpt-6.2-sol

- Arms: `final`, `final-b` and `orwell+verbs`, with no Gate and no `none`
  arm.
- Cases: 10 new cases by a writer who has not seen the results, from ten
  sources with a license that allows reuse. Three of them are in French.
- Runs: 120 blocks per case, each with all arms and models in random order:
  21,600 answers.
- Judges: opus, gpt-6.2-sol and mistral-large-4-0, frozen. The two judges
  from the other vendors are averaged per answer. Two bilingual people label
  60 answers first.
- Primary metric: an anchored score of 0 to 100 per answer, averaged over
  cases and models. A material factual error or an answer in the wrong
  language scores 0.
- Rule: all seven one-sided 95% bounds within margins that are justified on
  this scale before the run, and the A/A arm within the margins on both sides.
- Analysis: resample whole blocks of runs within each fixed case.

### Power and cost of the design of gpt-6.2-sol

By the estimate of gpt-6.2-sol, this design has 90% power at a true gap of
+0.25 points, from a normal simulation. The same review estimates that 80%
power on the mean gap at +0.25 needs 128 to 275 independent cases. This report
did not check either estimate. A round of 10 cases backs a claim about those
10 cases and these six models only.

Estimated cost: $1,256 to $1,449.

## Costs of rounds 1 to 8

The cost of each round counts the answer and the judges of each row of
`results.jsonl`, at the measured cost of one call per model and role, at API
rates, with no cache discount (`analysis/cost_rounds.py`). The price per
call comes from one probe on case B06, and vibe calls get a range.

| Rounds | Rows | Estimated cost at API rates |
|---|---|---|
| 1 to 4 | 7,952 | $494 to $531 |
| 5 | 3,312 | $246 to $268 |
| 6 | 2,484 | $184 to $201 |
| 7 | 414 | $48 |
| 8, stopped | 1,097 | $82 to $89 |
| All | 15,259 | $1,055 to $1,137 |

These figures are estimates. One probe per model and role sets each price,
so the cost of a real call can be higher or lower. The figures omit failed
calls, retries and the first answer of each `+gate` row (gpt-6.2-sol). Round 8
has 10 saved answers without a row (`data/round8/answers.jsonl`).

## Scripts of this report

The scripts are in `analysis/`, next to their outputs.
`analysis/MANIFEST.md` has the command for each table and the data files
that it reads.

- `cache.py` scores the rows of a round once, with the parser, and saves them
  for the other scripts.
- `sens.py` prints the five measures of the section "Sensitivity of the
  results to each flaw".
- `opus.py` prints the gaps, failed checks and passes of `first-person` and
  `inanimate-subject` on opus.
- `construct.py` prints the constant items, the weight of the French cases
  and the chance that a case is absent from a draw.
- `r1none.py` prints the gaps of round 1 against `current`.
- `claims.py` checks repeated answers, the footer of vibe, `cell_problems`,
  the bytes of the arm files and the facts check of B14.
- `metric_count.py` counts the metrics that every arm has on each model.
- `grid.py` prints the answers, arms, models, cases and runs of each round.
- `power.py` is the normal check of the power of the rule.
- `cost_rounds.py` and `cost_design.py` price the rounds and the two designs.
- `analysis/fable-rerun/` has portable copies of the scripts of Fable, which read the
  caches of `cache.py`.
