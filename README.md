<p align="center"><img src=".claude-plugin/icon.png" alt="" width="128"></p>

# skinsuit

With skinsuit, a coding agent writes plain, factual text: its chat replies, and
the docs, commits and issues that it writes for others. It ships English and
French, and you can add a language.

## Before and after

A paragraph from an analysis of the issue queue of Drupal core. Claude Sonnet
5.5 rewrote it with skinsuit, then fixed the hits that `check.py` printed for
its draft. `check.py` prints 4 hits for the original and none for the rewrite.

<table>
<tr><th width="50%">Original</th><th width="50%">With skinsuit</th></tr>
<tr>
<td valign="top">

> The kill-rate gap is the louder signal. **A first-time contributor's first issue is 2.9× more likely to be closed without a fix** than a veteran's. This isn't just about veterans writing better issues — the project also trusts veteran-authored issues with serious triage. New contributors face a much higher bar for their first issue to be taken seriously.

</td>
<td valign="top">

> The gap in kill rates is the stronger signal. A first-time contributor's first issue is 2.9× more likely than a veteran's to be closed without a fix. Better issue writing by veterans is only part of the reason. People in the project also trust the issues that veterans write and triage them seriously. New contributors face a much higher bar before those people take their first issue seriously.

</td>
</tr>
</table>

A comment of Claude Sonnet 5.5 on an issue about sessions that never expire.
The prompt had the facts of the bug and a request for a diagnosis. It ran
once without skinsuit and once with it.

<table>
<tr><th width="50%">Without skinsuit, 277 words</th><th width="50%">With skinsuit, 154 words</th></tr>
<tr>
<td valign="top">

> I looked into why sessions never expire, and the cause is in `get_user()` in `cache.py`.
>
> **Cause:** the session expiry is stored as a naive datetime, but `get_user()` compares it with `datetime.now(timezone.utc)`, which is timezone-aware. Python can't order a naive and an aware datetime, so the comparison raises `TypeError`. A bare `except Exception` around it catches the error and returns the cached session. The expiry check therefore never rejects a session, and every session that reaches it stays valid. This has a security impact, because sessions that should have expired are still accepted.
>
> **Proposed fix:**
> 1. Make both sides of the comparison timezone-aware. If the stored expiries are in UTC, we can attach UTC to them when they're read (`expiry.replace(tzinfo=timezone.utc)`) and ideally store aware datetimes from now on. We need to confirm how they're written first. If they're in local time, labeling them as UTC would shift each expiry by the UTC offset. Any existing records also need to be handled, including during a transition where naive and aware values could both be present.
> 2. Narrow or remove the `except Exception`, so that a failed expiry check can't return the session as valid. If any expected errors need handling there, they should be caught specifically and the session rejected.
> 3. Add regression tests showing that an expired session is rejected and an unexpired one is accepted, using the same kind of expiry value that production stores.
>
> Once the check works, sessions that are already past their expiry will be rejected, so some users may need to log in again.
>
> I haven't made a fix yet. Would you like me to go ahead with it? I'd start by checking how session expiries are written.

</td>
<td valign="top">

> Sessions never expire because of an error in `get_user()` in `cache.py`:
>
> 1. The function compares the session expiry, a naive `datetime`, with `datetime.now(timezone.utc)`, which is timezone-aware.
> 2. Python raises `TypeError` for this comparison.
> 3. A bare `except Exception` catches the error and returns the cached session. As a result, every session stays valid.
>
> I propose this fix:
>
> - Make the expiry timezone-aware before the comparison. If the stored values are in UTC, attach `timezone.utc` to them. We need to confirm their time zone first, because a wrong one would shift the expiry time.
> - Remove the broad `except Exception`, or narrow it to the errors that need a fallback. An error in the expiry check should never make a session valid.
> - Add tests for an expired session and an unexpired session, each with a naive stored expiry.
>
> With this fix, users whose sessions are past their expiry will have to sign in again.
>
> I can make this change if you'd like.

</td>
</tr>
</table>

## What it catches

The skill bans the shapes that mark text as written by a model. Four of them:

- the remarks to the user: `You're absolutely right`, `Great question`, offers
  of more help
- every em dash, and `meaning` or `means` used as a link
- a contrast with a claim that nobody made: `not just X but Y`
- a stack of three nouns: `API key scope gap`

The full catalog, with examples, is in
[`references/tells.md`](skills/skinsuit/references/tells.md). For text that
people read outside the chat, the caps are 180 words per block and 25 words
per sentence.

skinsuit has four parts:

- the skill: the rules, the catalog of tells, and a rule to rewrite a text that
  exists
- the Digest: a short form of the rules, in the context of every chat, and of
  each subagent in Claude Code, Codex CLI and Antigravity
- the Gate: a check of each chat reply and of the Markdown lines that the turn
  added, which lists the hits with the next prompt, so that the model fixes
  them in the next reply, or stops the turn once for a hit in a file
- the checker: a script that checks Markdown files

## Install

skinsuit needs no Python. The plugin ships its programs as frozen executables
in `executables/<target>/`, where `<target>` is `Linux-x86_64`,
`Linux-aarch64`, `Darwin-arm64`, `Darwin-x86_64` or `Windows_NT-x86_64`.

In Claude Code, Codex CLI and Antigravity, the plugin downloads its parser in the background
on its first session. The parser is two frozen parts, a runtime and a model, in
`${XDG_DATA_HOME:-~/.local/share}/skinsuit/parser`. Until the download ends,
the Gate runs only the marker lists.

The download is the only network access of skinsuit. It fetches the parts from
GitHub (`github.com`, `release-assets.githubusercontent.com`) and checks the
SHA-256 of each archive against `skills/skinsuit/parser.json`. The hooks, the
Gate and the checker run on your machine and send no text.

### Claude Code

```text
/plugin marketplace add tresbientech/skinsuit
/plugin install skinsuit@skinsuit
```

### Codex CLI

```sh
codex plugin marketplace add tresbientech/skinsuit
codex plugin add skinsuit@skinsuit
```

Codex runs the hooks of a plugin only after you review and trust them, so
accept the hooks of skinsuit when Codex asks.

### Antigravity

One plugin works in Antigravity CLI (`agy`), Antigravity IDE and Antigravity
2.0 App. Clone the `dist` branch and install the folder:

```sh
git clone --depth 1 -b dist https://github.com/tresbientech/skinsuit
agy plugin install ./skinsuit
```

The branch `dist` has no history, so clone it again and run `agy plugin install`
at each update.

On Windows, Claude Code runs the hooks of skinsuit with Git Bash, or with
PowerShell when Git for Windows is missing.

### Other agents

skinsuit also works in Gemini CLI, Cursor, Copilot CLI, the Claude apps and
any agent that reads skills. Their steps are in [INSTALL.md](INSTALL.md).

## Turn it off

Send `stop skinsuit` or `normal mode` as a whole prompt. The Gate stops for the
session, and the model drops the rules. Send `skinsuit` to turn it on again.

## The Gate

By default, the Gate reminds: it lists the hits of a reply with the next
prompt. Every family checks every reply. With `"gate": "block"` in the
settings, a reply is rewritten at once when a blocking family hits it. The
detected language must be one of the languages of that family. A reply with no
detected language only reminds. The rewrite only gets reminders, so a reply is
never blocked twice.

The Gate detects the language from the script of the letters first. Then it
counts the stopwords of each language that uses that script, and a word that
several languages share weighs less. The detected language is the one with a
clear lead. The language with the top score, even without a clear lead, starts
the parser.

Once the parser is installed, the Gate also parses each reply in the
background when English has the top score. Its hits for noun stacks, a dropped `that`, inanimate subjects and
long gaps join the reminder of the next prompt, and they never block.

The Gate also checks the Markdown files that the model edits in a turn. Each
edit call records the lines that it added, and the Gate checks only those
lines. The edit calls are Edit and Write in Claude Code, `apply_patch` in Codex
CLI, `write_file` and `edit_file` in Antigravity, and `write_file` and `replace` in Gemini CLI. The Gate reads the whole
file, so that it parses a fence or front matter in context. When a later edit
of the turn changes or removes a line, that line drops out. The Gate checks the
files under the folder of the session only. It leaves out the edits of a shell
command and of another session. It also leaves out the edits of a subagent in
Claude Code and Codex CLI. Each subagent in Antigravity runs in its own
conversation and checks its own edits. Gemini CLI does not mark the edits of a subagent, so
the Gate checks them. Each file gets its own detected language, and the Gate
lists each of its hits as `file:line`. In an English file, the parser also
checks the added lines in the background. Each of its hits has the file and no
line number. These hits join the reminder of the next prompt, and never block.

With the setting `files`, you choose what the Gate does on a hit in a file:

- `ask`, the default: the Gate stops the turn once. The model shows the hits
  and asks you to pick one of four answers: fix now, leave it, always fix, or
  never ask.
- `fix`: the Gate stops the turn once, and the model fixes the lines.
- `remind`: the hits join the reminder of the next prompt.

For "always fix" and "never ask", the model runs this command, which saves
`fix` or `remind` in the settings file of your user:

```sh
executables/<target>/skinsuit settings files fix
```

A turn that the Gate stops for a file gets the hits of its reply in the same
message, to avoid in the next reply. In a run of Claude Code that has no
person to answer, such as `claude -p`, `ask` acts as `fix`. For such a run in
Codex, Antigravity (`agy -p`) or Gemini CLI, set `files` to `fix` or `remind`, so that the run ends on
its result and not on the question.

A family can block only when its marker list has the line `! Block: true`. The
shipped families set it when they hit text written by people once per 10,000
words or less. The
[guide for contributors](https://github.com/tresbientech/skinsuit/blob/dev/CONTRIBUTING.md)
has the command that measures it.

To see what the hooks did, run `doctor` with the name of the host. To run one
payload again, use `replay`. Both run through the executable in the plugin
folder (`skinsuit.exe` on Windows):

```sh
executables/<target>/skinsuit doctor claude
executables/<target>/skinsuit replay claude reply < payload.json
```

The hooks write their state, their log and the last payload of each event in
`${XDG_STATE_HOME:-~/.local/state}/skinsuit`.

A replay reads the current state, the added lines of the turn and the transcript.
The state, the last payloads and the log stay as they were, and the parser stays
idle.
A replay prints the log entry to stderr, with the record that the hook read from
the payload. The record leaves out the text of the reply. A replay of a Stop
shows the block that the first Stop of its turn would get.

## Settings

skinsuit reads `~/.config/skinsuit/config.json`, then the first
`.skinsuit.json` from the working folder upward. A later file overrides
`families`, `gate` and `files`. The lists of `markers` and the values of
`digest` add up.

```json
{
  "markers": {"en": ["my-markers.txt"], "any": ["my-any.txt"]},
  "families": {"em-dash": "off", "copula-substitute": "remind", "staged-emphasis": "off"},
  "digest": "my-rules.md",
  "gate": "block",
  "files": "ask"
}
```

- `markers`: more marker lists and stopword files, in one list of paths per
  language. The key is the language of the lists under it, or `any` for a list
  that applies to every language. A language key needs stopwords: a shipped
  file in `stopwords/`, or a stopword file of your own. A marker list is a text file that has one
  family: see "Marker lists" and "Add a language". A list with the
  `! Family:` name and the language of a shipped list adds its entries to that
  family, which keeps its `! Phrasing:`, `! Group:` and `! Block:` lines. A file with a `! Script:`
  line and no `! Family:` line is a stopword file, and it adds its words to its
  language. It goes under the key of its own `! Lang:` line, never under `any`.
- `families`: the action of a family: `remind`, `block`, `off` or `reply-only`. The name has
  no language suffix and covers every language of that name: `"em-dash": "off"`
  turns off both the English and the French list. `block` needs `! Block: true`
  in every list of that name. With no setting, the flag of each list applies. The four
  families of the parser (`noun-stack`, `dropped-that`, `inanimate-subject` and
  `long-gaps`) take `remind`, `off` or `reply-only`. With all four off, the plugin neither
  installs nor runs the parser. `reply-only` turns a family off for the lines
  that a turn adds to files, and keeps its default action for replies. The
  Gate applies it, and `skinsuit check` does not, since a draft can be a text
  to post. A key can also be the id of a group: `"staged-emphasis": "off"` sets
  the action of every family of that group, in every language. The
  [README of SlopMarkers](https://github.com/tresbientech/SlopMarkers#the-groups)
  has the table of the groups. In one file, the key of a family overrides the
  key of its group, and a later file still overrides per family. `block` on a
  group needs `! Block: true` in every list of its families, whatever the keys
  of those families. A list of your own
  without a group follows the group of the shipped lists of its name.
- `digest`: a Markdown file to add before the Digest, in Claude Code, Codex CLI,
  Antigravity and the installs for Cursor and Copilot CLI. Gemini CLI reads the Digest from
  the extension, without this file.
- `gate`: `remind` or `block`.
- `files`: `ask`, `fix` or `remind`, for the hits in the lines that a turn adds
  to files. `skinsuit settings files VALUE` writes it in the user file only. When
  a `.skinsuit.json` sets another value, the command prints the value that
  applies in the folder.

An error in a settings file shows as a message in the session. A
`.skinsuit.json` in a project can add text to the context of the model, like
the `CLAUDE.md` of the project. Its paths must stay in its folder, so read the
file before you open a project that you do not trust.

## Marker lists

A marker list is a UTF-8 text file with one marker family. The shipped lists
come from [SlopMarkers](https://github.com/tresbientech/SlopMarkers), and
skinsuit has a copy of one of its releases. Send a change of a shipped list
there. A list starts with header lines, then has one entry per line:

```
! Family: negative-parallelism
! Description: A contrast frame such as "not just X but Y", which denies a claim that nobody made.
! Phrasing: State the claim. Drop the contrast frame.
! Group: false-contrast
! Group phrasing: State the claim. Drop the denial.
! Block: true
! Match: It is not just a cache but a store.
! Clean: If it is not cached, it is fetched from disk.
/(?i)\bno\s+\w+,\s*no\s+\w+/
robust
deep dive
leverag*
```

[FORMAT.md](https://github.com/tresbientech/SlopMarkers/blob/main/FORMAT.md)
in SlopMarkers has the rules for each line. A list of your own follows them,
with three differences: its language is its key in the `markers` setting, it
needs no `! Description:` line, and it needs neither the header lines of a
release nor a file name equal to its `Family`.

The lines `! Group:` and `! Group phrasing:` are optional in a list of your
own, and they go together. With them, a group key of `families` covers your
list. The id is one of the shipped groups or a new one, and it differs from
the name of every family. Every list of one family name has the same group or
none, so a list that adds entries to a shipped family repeats the group of that
family or leaves it out.

skinsuit shows a bad list as a message in the session. The message has the
path of the file, and the line number when the error has one.

## Add a language

A language is one stopword file and the marker lists of its tells. To write one:

1. Copy a stopword file of the same script, such as
   `skills/skinsuit/scripts/stopwords/fr.txt`, to a file named after the code
   of the language, such as `es.txt`, in the same folder.
2. Set the two header lines: `! Lang:` with the code, and `! Script:` with the
   scripts of the letters, such as `LATIN`. Replace the words with the stopwords
   of the language, one word per line.
3. Write one `.txt` list per family in the folder `markers/<lang>/` of
   SlopMarkers, with the code of the language as the folder name. Write the
   `! Description:`, `! Phrasing:` and `! Group phrasing:` lines in the language.

For your own use, list the `.txt` files under the code of the language in the
`markers` setting, such as `"markers": {"es": ["my-es.txt"]}`. Write no
`! Block:` line in a list, so that each family only reminds. To add the language
to skinsuit, follow the
[guide for contributors](https://github.com/tresbientech/skinsuit/blob/dev/CONTRIBUTING.md).
The parser checks for readable sentences run when English has the top score.

## Upgrade

The key `bans` of the settings became `markers`, with one list of paths per
language. A list that was under `bans` goes under the key of its language, and a
list for two languages goes under both keys. The French families have no `-fr`
suffix now, so `"em-dash"` or `"x-means-y"` in `families` covers
the English and the French list. A list has no `! Lang:` line any more. A
settings file or a list in the old form is refused.

The shipped lists have a group since release `2026.12.05` of SlopMarkers. A
list of your own loads as before. One case is refused: a family of your own
with the name of a group, such as `stock-words`. Rename that family.

## Check a draft

Run the executable in the plugin folder. `<target>` is `$(uname -s)-$(uname -m)`,
or `Windows_NT-x86_64` on Windows (`skinsuit.exe`):

```sh
executables/<target>/skinsuit check draft.md
executables/<target>/skinsuit check path/to/repo docs
```

The first form checks files. The second checks the tracked Markdown of a git
repo, limited to the paths after it. The command prints each hit with its line,
and it exits 1 on a hit of a marker family. Run it with `--help` for the other
options.

After the hits, the command prints a count per group and language, with the
fix of that group:

```
draft.md:3 negative-parallelism [en]: is not just
draft.md:3 negative-parallelism [en]: not just a cache but
draft.md:5 straw-argument [en]: You might think
false-contrast [en]: 3 hits -> State the claim. Drop the denial.
```

The command reads the settings files of the section "Settings". It looks for
`.skinsuit.json` from the repo upward, or from the folder of the first file.
It prints the path of each settings file that it read. A family set to `off`
there is not checked. Every family that is on checks every file.

The parser checks for readable sentences run when English has the top score. They run through the parser parts, which `check`
finds on its own. The plugin downloads them on its first session. To download
them by hand:

```sh
executables/<target>/skinsuit parser fetch
```

To remove the parser, delete `${XDG_DATA_HOME:-~/.local/share}/skinsuit/parser`, and set its four
families to `off` so that the plugin does not download it again.

## Contribute

The branch `main` has the text files: the skill, the rules and the catalogs.
The branch `dist` has the plugin with its executables, and the hosts install
from it. The work, the tests and the evals are on the branch `dev`, so send
pull requests to `dev`.
The [guide for contributors](https://github.com/tresbientech/skinsuit/blob/dev/CONTRIBUTING.md) has the checks to run.
The data of the Behavioral tests of the skill is in the dataset
[tresbientech/skinsuit-behavioral-tests](https://huggingface.co/datasets/tresbientech/skinsuit-behavioral-tests)
on Hugging Face.

## Credits

The catalog of tells draws on
[Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
by WikiProject AI Cleanup, and on
[blader/humanizer](https://github.com/blader/humanizer) v4.0.0, under the MIT
license. The parser checks follow Clark, Martin and Mahowald,
[Why is AI-generated language so hard to understand?](https://arxiv.org/html/2610.29162v1)
(arXiv 2610.29162). The corpus has Python PEPs, articles of the French
Wikipedia, and posts of the European Commission, Global Voices and The
Document Foundation, listed in the [corpus sources](https://github.com/tresbientech/skinsuit/blob/dev/evals/corpus/SOURCES.md).

## See also

- [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman), a skill
  for terse answers with fewer output tokens.
- El Attar, Dönmez, Maurer and Falenska,
  [A Systematic Analysis of Linguistic Features in AI-Generated English Text Detection Across Domains and Models](https://arxiv.org/abs/2606.04177)
  (arXiv 2606.04177).

## License

MIT. See `LICENSE.txt`. Each file of the
[corpus](https://github.com/tresbientech/skinsuit/tree/dev/evals/corpus) has
its own license, which its `SOURCES.md` lists. The marker lists in
`skills/skinsuit/scripts/markers/` are a copy of a release of SlopMarkers,
under GPL-3.0-or-later. Each imported marker entry has the license of its source, in
`skills/skinsuit/scripts/markers/LICENSES/`.
