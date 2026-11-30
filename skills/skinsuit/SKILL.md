---
name: skinsuit
description: Use when writing or revising prose that people read, such as issue summaries, comments, merge request descriptions, change records, commit messages, documentation and code comments. Gives the rules for plain, factual English without AI writing tells, and a checker to run on a draft.
---

# Write plain, factual prose

Readers of an issue queue skim. They trust text that states facts in short
sentences, and they skip text that sounds like a sales page or a chatbot.

## When to use this guidance

Use it for any text that a person reads:

- issue summaries and comments, and the descriptions of merge requests
- change records, release notes and commit messages
- READMEs, handbook pages, plans and design notes
- code comments of more than one line

Skip it for code, configuration and data files.

For text on an issue tracker or a code forge, read `references/surfaces.md`
first. It covers disclosure, comments, merge requests and commit messages.

## The caps

- A block has 180 words at most. A block is the text under one heading, or one
  list, or one comment.
- A sentence has 25 words at most. Count the long ones. Split a chain of
  clauses into separate sentences.
- A list of three actions is three sentences or three bullets.
- Use short, common words and the active voice. Keep the technical terms that
  the reader needs.

## Facts only

Give the facts: what a thing is, and what it does. Leave out interpretation, speculation and
hedging. A plan or a proposal may recommend, and it states why.

Write about the subject. Leave out how you wrote the text: no `compiled from`,
no `the table below compares`. Name an older version only in a change record,
release notes or an upgrade guide.

## Banned shapes

Each shape below marks text as written by a model. The full catalog, with
examples, is in `references/tells.md`.

- a contrast with a claim that nobody made: `not just X but Y`,
  `it's not X, it's Y`, a final `, no guessing`
- a staged opening: `here's the thing`, `the real problem is`,
  `the hard part is`, `at its core`, `Let's dive in`
- a closing line that repeats the paragraph: `In short, ...`,
  `Ultimately, ...`, `That distinction matters.`
- an answer to an objection that nobody raised: `To be clear`,
  `A tempting approach would be`
- a cleft: `X is what Y does`, `it is X that Y`. Write `Y does X`.
- a quantifier in place of a fact: `does little`, `worth less than it looks`
- a trailing clause that adds nothing: `, highlighting its importance`
- a long verb in place of `is` or `has`: `serves as`, `functions as`
- any `means`. Write an imperative, `is`, or the link itself: `so`,
  `because`, `which causes`.
- a list of bullets that start with a bold label and a colon
- a list of three items when the meaning needs fewer
- any em dash, and a spaced en dash or ` -- ` used as a dash. Use a comma, a
  colon, parentheses or a period.
- buzzwords such as `robust`, `seamless`, `leverage`, `crucial`

## Readable sentences

Short sentences can still be hard to read. Write the plain form:

- Keep the optional `that`: `the file that I changed`, `so that it runs`.
- Break a stack of three nouns: `the path of the backup file`, not
  `backup file path`.
- Give actions to people and programs, in literal words. A program `returns
  False`; it does not `swallow the error`. A program `prints`, `writes` or
  `exits`. A file or a table `has` or `contains`. Things do not `want`,
  `promise`, `ask`, `refuse`, `name`, `say`, `tell`, `hold`, `keep`, `carry` or
  `give`.
- Keep a subject near its verb. Move a long insertion into its own sentence.
- Use a noun as a noun: `add a footnote`, not `footnote it`.
- Use common word pairs. Spell out a coined phrase such as
  `reader-patience budget`.
- Name the link between two facts with `so`, `because` or `which causes`.
- Name the relation between two things with a verb, such as `calls` or
  `owns`, in place of `associated with` or `tied to`.

## Structure

Decide the shape before the words:

1. Write the question that the block answers. A block with no question goes.
2. When the answer is a set, write a list, with one fact per bullet.
3. State a rule once, at the first place that it applies to.
4. Order blocks by what the reader decides, in that order. A caveat comes after
   the thing that it limits.
5. A reply opens with the decision. Keep only the facts that the reader lacks.
6. Write each heading as the topic of its section. Cut a first sentence that
   only repeats the heading.

After the second edit of a document, read all of it before a third edit.

## Code comments

A comment states a fact that the code below cannot show. Use a plain verb.
The history of a change goes in the commit message. Write a comment when:

- a guard checks input from outside the program
- a correct line looks like a bug
- a constant encodes a fact that the code cannot show
- the order of two steps changes the result
- a field is valid only in some states
- an exported symbol needs its contract, in 8 lines or fewer
- a call fails in a way that its signature does not show

## Before you post

1. Run the checker on the draft:

   ```sh
   python3 scripts/check.py draft.md
   ```

   It prints each hit with its line and exits 1. With spaCy and its model
   installed, it also runs the parser checks for readable sentences. Install
   them from `scripts/requirements-parser.txt`.
2. Compare the rewrite with the draft. Every name, number, date, link and claim
   must still be there.
3. Read the draft again for closing lines and lists of three. The checker finds
   few of them.
