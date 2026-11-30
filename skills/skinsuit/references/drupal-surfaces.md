# Writing for drupal.org

These rules add to the ones in `SKILL.md`. They come from `core/AGENTS.md` in
Drupal core and from the Drupal policy on the use of AI.

## Before you write

`core/AGENTS.md` discourages the use of a model for drupal.org prose:
comments, issue posts, merge request posts, change records, release notes and
commit messages. When the operator asks for such text anyway, start your reply
with a notice. In the notice, ask the operator to rewrite the result in their
own words before they publish it. Then write the text and apply these rules.

The policy has the same rule: use your own words, and keep the text short. A
person who posts the text stands behind it.

## Disclosure

- End the text with this line, verbatim: `Generated with the help of an
  LLM.` Leave out the model, the vendor and the tool. In Drupal core,
  this line is required on every published text (`core/AGENTS.md`).
- When the issue or merge request template has a section on AI, fill it in
  as well. The policy has this example:
  `AI-Generated: Yes (Used [tool] to [what the tool did].)`
- Add no disclosure to source files, or to the chat with the operator.

## Content

- State facts. Leave out interpretation, speculation, recommendations and
  hedging.
- Do not narrate what the reader sees: `as you noticed`,
  `exactly what you see`.
- Code comments follow `SKILL.md`. Drupal adds no rule for them.

## Issue summaries

- Fill the sections of the template of the project. Leave out a section that
  has nothing to say.
- State the problem, its cause and the direction of the fix.
- Keep each section under 180 words. The issue queue lists many issues, and
  readers scan them.

## Comments

- Post new content only. Do not restate the issue or earlier comments, even as
  thanks or agreement. If you have nothing new, do not post.
- Put no headings in a comment of less than 180 words.
- Avoid the stock phrases that `core/AGENTS.md` lists: `whether X or Y`,
  `X rather than Y`, `I believe`, `not only X but also Y`.

## Merge request descriptions

- Fill the template of the project, and link the issue.
- State what changed and how you tested it. The diff shows the code, so do not
  describe it line by line.

## Change records

- Write for a developer who upgrades. State what changed, from which version,
  and what the developer must do.
- Show code before and after the change when the change breaks code.

## Commit messages

Drupal uses this form:

```text
{type}: #{issue-id} Short summary of the change

By: drupal-username
```

- The types are `feat`, `fix`, `docs`, `refactor`, `test`, `ci`, `perf`,
  `task` and `revert`.
- Apply the caps of `SKILL.md` to the summary and the body.
- Add no trailer that credits a model: no `Co-Authored-By` or `Signed-off-by`
  for a model, no `Assisted-by`, no emoji footer. Trailers for people stay.
- Give the message as plain text, outside a code block.

## Translation

When you translate or edit text that a person wrote, keep their voice. The
disclosure and the rules of this file do not apply.

## Sources

| Source | Sections used |
|---|---|
| [`core/AGENTS.md`](https://git.drupalcode.org/project/drupal/-/blob/main/core/AGENTS.md) in Drupal core | 1, 2 and 5 |
| [Policy on the use of AI when contributing to Drupal](https://www.drupal.org/docs/develop/issues/issue-procedures-and-etiquette/policy-on-the-use-of-ai-when-contributing-to-drupal) | disclosure, own words |
| `skills/drupal-gitlab/references/commit-messages.md` in [AI Best Practices for Drupal](https://www.drupal.org/project/ai_best_practices) | commit format |
