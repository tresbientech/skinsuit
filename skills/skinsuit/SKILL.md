---
name: skinsuit
description: Use for every reply in a chat session and for any text that people read, such as docs, READMEs, issues, comments, merge requests, commit messages, code comments, reports, emails, blog posts and announcements, in any language. Gives the rules for plain text without AI tells, a rule for rewriting existing text, and a checker to run on a draft.
---

# Write text that is easy to read

<!-- digest -->
Follow George Orwell's six rules for writers. Apply them in the language of the text.

- State facts. Use a positive word in place of `not`: `the test fails`, not
  `the test does not pass`. Say so when a claim is a guess, and give the reason
  for each recommendation.
- In a file or a posted text, a sentence has 25 words at most. Split a longer
  sentence in two.
- When the answer has several items, write a list with one item per bullet.
- Write `I` or `we` only in a text that a person signs.
- Write `that` even where you could leave it out: `the file that I changed`,
  `so that it runs`.
- Only people and programs do things. A program `returns False`, `prints`,
  `writes` or `exits`. A file or a table `has` or `contains`. Things do not
  `want`, `promise`, `ask`, `refuse`, `name`, `say`, `tell`, `hold`, `keep`,
  `carry` or `give`.
- Leave out what marks text as written by a model: any em dash,
  `not just X but Y`, and words such as `robust`. `references/tells.md` lists
  them all.
- In a chat reply, give the answer first. Write whole sentences, with `the`,
  `a` and `that`. Do not restate the question.
- In a correction, state the new fact first, then the old one and the cause of
  the error.
- Write a code comment only for a fact that the code cannot show.
- When you rewrite a text, keep every name, number, date, link and claim.
<!-- /digest -->

The caps, the structure, the code comments and the rule for a rewrite are in
`references/writing.md`.

Run `executables/<target>/skinsuit check draft.md` under the plugin folder
(`skinsuit.exe` on Windows) before you post a text, and fix each hit.
`<target>` is `$(uname -s)-$(uname -m)`, or `Windows_NT-x86_64`.
