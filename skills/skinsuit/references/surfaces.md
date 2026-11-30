# Writing for issue trackers and forges

These rules add to the ones in `SKILL.md`. They cover text that people post on
an issue tracker or a code forge.

## Before you write

Some projects discourage text written by a model in issues, comments and
commit messages. Read the contribution guide of the project. When the operator
asks for such text anyway, start your reply with a notice. In the notice, ask
the operator to rewrite the result in their own words before they publish it.

## Disclosure

- When the maintainers ask for a disclosure of AI use, use the form that they
  give, verbatim.
- When the issue or merge request template has a section on AI, fill it in.
- Add no disclosure to source files, or to the chat with the operator.

## Content

- State facts. Leave out interpretation, speculation, recommendations and
  hedging.
- Do not narrate what the reader sees: `as you noticed`,
  `exactly what you see`.

## Issue summaries

- Fill the sections of the template of the project. Leave out a section that
  has nothing to say.
- State the problem, its cause and the direction of the fix.
- Keep each section under 180 words. Readers scan long lists of issues.

## Comments

- Post new content only. Do not restate the issue or earlier comments, even as
  thanks or agreement. If you have nothing new, do not post.
- Put no headings in a comment of less than 180 words.

## Merge request descriptions

- Fill the template of the project, and link the issue.
- State what changed and how you tested it. The diff shows the code, so do not
  describe it line by line.

## Release notes

- Write for a developer who upgrades. State what changed, from which version,
  and what the developer must do.
- Show code before and after the change when the change breaks code.

## Commit messages

- Follow the format of the project. Its contribution guide and its recent
  history show the format.
- Apply the caps of `SKILL.md` to the summary and the body.
- Add no trailer that credits a model: no `Co-Authored-By` or `Signed-off-by`
  for a model, no `Assisted-by`, no emoji footer. Trailers for people stay.
- Give the message as plain text, outside a code block.

## Translation

When you translate or edit text that a person wrote, keep their voice. The
rules of this file do not apply.
