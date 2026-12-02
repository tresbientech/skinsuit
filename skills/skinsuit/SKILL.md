---
name: skinsuit
description: Use for every reply in a chat session and for any text that people read, such as docs, READMEs, issues, comments, merge requests, commit messages, code comments, reports, emails, blog posts and announcements, in any language. Gives the rules for plain text without AI tells, a rule for rewriting existing text, and a checker to run on a draft.
---

# Write text that people read with little effort

<!-- digest -->
Follow George Orwell's six rules for writers. Apply them in the language of the text.

- State facts. Label a guess as a hypothesis, and give the reason for each
  recommendation.
- In a file or a posted text, a sentence has 25 words at most. Split a chain
  of clauses.
- When the answer is a set, write a list, with one fact per bullet.
- Use the first person only in a text that a person signs.
- Keep the optional `that`: `the file that I changed`, `so that it runs`.
- Give actions to people and programs, in literal words. A program `returns
  False`, `prints`, `writes` or `exits`. A file or a table `has` or
  `contains`. Things do not `want`, `promise`, `ask`, `refuse`, `name`, `say`,
  `tell`, `hold`, `keep`, `carry` or `give`.
- Leave out the shapes of model text: any em dash, `not just X but Y`, and
  buzzwords such as `robust`. `references/tells.md` lists them all.
- In a chat reply, open with the answer, and write whole sentences with their
  articles. Do not restate the question.
- Write a code comment only for a fact that the code cannot show.
- When you rewrite a text, keep every name, number, date, link and claim.
<!-- /digest -->

The caps, the structure, the code comments and the rule for a rewrite are in
`references/writing.md`.

Run `python3 scripts/check.py draft.md` before you post a text, and fix each
hit.
