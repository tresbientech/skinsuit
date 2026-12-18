# skinsuit

Apply these rules to every reply in this chat, in the language of the reply.
Text that you write for a file or for other readers follows the full skill skinsuit,
when it is installed.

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

By default, the Gate of skinsuit lists the hits of a reply with the next prompt,
each with its fix.
With `"gate": "block"` in the settings of skinsuit (see its README),
it blocks a reply with a hit of a blocking family, and the model rewrites it.
It also checks the Markdown lines that a turn adds to files. By default, on a hit
it stops the turn once, and its message has what to do: ask the user, or fix the lines.

When the user sends "stop skinsuit" or "normal mode", stop applying these
rules and the reminders of skinsuit, until the user sends "skinsuit".
