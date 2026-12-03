# SKILL.md is a list of ten rules, and the full rules are in a reference file

In December 2026, rounds 5 to 8 of the Behavioral tests compared short skill
files with the skill of 811 words. Rounds 5 and 6 ran 23 cases on six models
from codex, vibe and claude, six times each. Round 7 ran on opus alone, and the
owner stopped round 8 at 1,097 of 2,484 answers. A byte copy of the 811-word skill ran
as an A/A arm, to measure the noise.

No short file passed the decision rule of the rounds. The owner chose the
316-word list for its 495 fewer words, and accepted a loss on opus:

- On all six models, round 6 found no loss beyond the noise. Its
  predecessor of 251 words failed 1,529 checks, the 811-word skill 1,546 and
  the A/A arm 1,524.
- On opus, the main model of the owner, the short lists scored about 2 points
  below the mean of the two 811-word arms: +2.1 in round 6 and +1.9 in round
  7. Opus answers failed about 30 more checks per 138 answers in round 7.
- Four lines copied from the 811-word skill fixed the first person on opus,
  from 16 to 29 passes of 30.

Every section that left SKILL.md is in `references/writing.md`, word for word.
The section "Check a draft" stays in SKILL.md as one line, and the pointer to
`references/tells.md` moved into the list.

## Considered options

- Keep the 811-word skill. It scored about 2 points higher on opus. On the
  other five models, the gaps of round 6 went both ways, within the noise.
- Run a round on 20 new cases that no arm was tuned on, at about $290 to
  $390. It could back a claim that the short list is as good. The owner chose
  to publish the rounds as exploratory work.
- Ship the 251-word list of round 6. Its opus answers failed the first person
  in 14 of 30 answers.

## Consequences

- The claim that the short list is as good as the 811-word skill stays
  unproven. Two reviews of the method, by Fable and by gpt-6.2-sol, found
  these flaws:
  - The rule passes a byte copy of the base in about 8 to 23% of rounds,
    by two simulations.
  - Rounds 6 to 8 tuned the short list on the cases that score it.
  - The choice of judge moves the loss on opus from 1.9 to 4.5 points.
- The 316-word list ran on opus alone in its near-final form. Round 8, on all
  six models, stopped at 1,097 of 2,484 answers.
- The Digest is the list of ten rules. The Gate still checks every banned
  shape and every parser pattern of `references/writing.md`.
- On 2026-12-03, the owner added one clause from the research on reading to
  the first rule: use a positive word in place of `not` (Clark and Chase 1972).
  The same change put the grammar terms of the list in plain words, and the
  list grew to 341 words. No round tested these changes.
- This record replaces ADR 0002. Rounds 5 to 8 replaced its Fisher's exact
  test with a byte copy of the base and fixed margins.
