# SKILL.md keeps only the rules whose removal lowered a metric

ADR 0003 replaces this record.

In December 2026, the Behavioral tests ran the skill on 17 cases with six
models from codex, vibe and claude. A judge from another vendor and a blind
**Arbiter** scored each answer. A rule stayed when its removal lowered a
metric, by a pooled one-sided Fisher's exact test at p < 0.05. A second run of
the same skill found no drop, so this limit finds no drops by chance.

The skill went from 1241 to 811 words. The list of banned shapes, the section
on facts and hypotheses, the steps of the Rewrite and the long intro went. The
chat rules stayed, and the rule on the first person moved into the structure
list.

## Considered options

- Keep the full skill. The cut skill had no drop, and a model has less text
  to follow.
- Rewrite the skill in a shorter style: terse, Simplified Technical English,
  the rules of Orwell, plain language or Basic English. Each rewrite had 1 to
  8 drops.
- Make each cut that had no drop alone. Six sections had no drop when cut
  alone. Cut together, they had drops on the answer first, the optional
  `that` and the first person.

## Consequences

- The Gate checks the banned shapes, and `references/tells.md` lists them.
  One line of the Digest has three of them, for the hosts that get only the
  Digest.
- Two lines came back after the tests, on the banned shapes and on drafts in
  the chat. No round tested them.
- The tests run with no tools, so they measure neither the pointers to the
  checker and to `references/tells.md` nor the table of the Surfaces. Those
  stay, because the static checks need them.
- The data of the tests is on Hugging Face, in
  `tresbientech/skinsuit-behavioral-tests`. Its 6.1 MB would triple the size
  of the repo, and the site shows each answer.
