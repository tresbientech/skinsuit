# SKILL.md is a list of ten rules, and the full rules are in a reference file

In December 2026, rounds 5 to 8 of the Behavioral tests compared short skill
files with the skill of 811 words. Each round ran 23 cases on six models from
codex, vibe and claude, six times each. A byte copy of the 811-word skill ran
as an A/A arm, to measure the noise.

No short file passed the decision rule of the rounds. The 316-word list
ships because no measure showed it worse than the noise of the A/A arm:

- In round 6, its predecessor of 251 words failed 1,529 checks on all models,
  the 811-word skill 1,546 and the A/A arm 1,524.
- On opus, that predecessor lost 1.9 points. Four lines copied from the
  811-word skill brought the loss to 0.7 points in round 7.

Every rule that left SKILL.md is in `references/writing.md`, word for word.

## Considered options

- Keep the 811-word skill. Its gain over the short list stayed within the
  noise in every round.
- Run a round on 20 new cases that no arm was tuned on, at about $380. It
  could back a claim that the short list is as good. The owner chose to
  publish the rounds as exploratory work.
- Ship the 251-word list of round 6. Its answers on opus, the main model of
  the owner, scored 1.9 points below those of the 811-word skill.

## Consequences

- The claim that the short list is as good as the 811-word skill stays
  unproven. Two reviews of the method, by Fable and by gpt-6.2-sol, found
  these flaws:
  - The rule passes a byte copy of the base in 14 to 23% of rounds.
  - Rounds 6 to 8 tuned the short list on the cases that score it.
  - The choice of judge moves the loss on opus from 1.9 to 4.5 points.
- The 316-word list ran on opus alone in its near-final form. Round 8, on all
  six models, stopped at 1,097 of 2,484 answers.
- The Digest is the list of ten rules. The Gate still checks every banned
  shape and every parser pattern of `references/writing.md`.
- This record replaces ADR 0002. Rounds 5 to 8 replaced its Fisher's exact
  test with a byte copy of the base and fixed margins.
