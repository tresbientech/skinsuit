# skinsuit

An agent skill for text that people read with little effort: the replies of a
chat session, and the text that an agent writes for others, such as docs,
commits, issues, emails and blog posts. It ships English and French, and you
can add a language.

skinsuit has four parts:

- the skill: the rules, a catalog of the patterns that mark text as written by
  a model, and a flow to rewrite a text that exists
- the Digest: a short form of the rules, in the context of every chat
- the Gate: a check of each chat reply, which lists the hits with the next
  prompt, so that the model fixes them in the next reply
- the checker: a script that checks Markdown files

## Install

| Host | Skill | Digest | Gate |
|---|---|---|---|
| Claude Code | yes | yes | yes |
| Codex CLI | yes | yes | yes |
| Gemini CLI | yes | yes | yes |
| Cursor | no | yes | no |
| Copilot CLI | no | yes | no |
| Claude apps | no | yes, by hand | no |

The hooks of Cursor and Copilot CLI cannot add a reminder to a prompt, so
these hosts get the Digest only. The scripts below need Python 3.9 or later.
Each `install.py` command takes `--remove`, which gives back the file as it
was before the install.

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

### Gemini CLI

The extension has the Digest. The installer adds the hooks of the Gate to
`~/.gemini/settings.json`. According to the site of Gemini CLI, Antigravity
CLI replaced it on 18 June 2026.

```sh
gemini extensions install https://github.com/tresbientech/skinsuit
git clone https://github.com/tresbientech/skinsuit
python3 skinsuit/scripts/install.py gemini
```

### Cursor

The installer writes the rule `.cursor/rules/skinsuit.mdc` in one project.
Cursor applies it to every chat of that project.

```sh
python3 skinsuit/scripts/install.py cursor --project path/to/project
```

### Copilot CLI

The installer adds the Digest to `~/.copilot/copilot-instructions.md`, between
two marker lines. It honors `COPILOT_HOME`.

```sh
python3 skinsuit/scripts/install.py copilot
```

### Claude apps

Paste the text of `skills/skinsuit/digest.md` into the personal preferences in
the settings of the Claude apps.

### Other agents

Ask your agent to install skinsuit, for example:

```text
Install the skill in skills/skinsuit of https://github.com/tresbientech/skinsuit,
and add its AGENTS.md to the instructions that you read in every session.
```

`AGENTS.md` at the root of the repo is a copy of the Digest. The Skills CLI
also installs the skill: `npx skills add tresbientech/skinsuit --global --agent '*'`.

The Digest is a copy for Cursor and Copilot CLI, and so is `AGENTS.md` for
the other agents. After an update of skinsuit, run the install again, or ask
your agent again.

## Turn it off

Send `stop skinsuit` or `normal mode` as a whole prompt. The Gate stops for the
session, and the model drops the rules. Send `skinsuit` to turn it on again.

## The Gate

By default, the Gate reminds: it lists the hits of a reply with the next
prompt. With `"gate": "block"` in the settings, a reply with a hit of a
blocking family is rewritten at once. The rewrite only gets reminders, so a
reply is never blocked twice.

A family can block only when `block` is true in its ban file. The shipped
families set it when they hit people's text once per 10,000 words or less
(`python3 evals/run.py corpus`).

To see what the hooks did, run `doctor` with the name of the host. To run one
payload again, use `replay`:

```sh
python3 skills/skinsuit/scripts/hook.py doctor claude
python3 skills/skinsuit/scripts/hook.py replay claude reply < payload.json
```

The hooks write their state, their log and the last payload of each event in
`${XDG_STATE_HOME:-~/.local/state}/skinsuit`.

## Settings

skinsuit reads `~/.config/skinsuit/config.json`, then the first
`.skinsuit.json` from the working folder upward. A later file overrides
`families` and `gate`. The values of `bans` and `digest` add up.

```json
{
  "bans": ["my-bans.json"],
  "families": {"em-dash": "off", "copula-substitute": "remind"},
  "digest": "my-rules.md",
  "gate": "block"
}
```

- `bans`: more ban files. A ban file with `lang` and `stopwords` adds a
  language: see "Add a language".
- `families`: the action of a family: `remind`, `block` or `off`.
- `digest`: a Markdown file to add before the Digest, in Claude Code, Codex CLI,
  and the installs for Cursor and Copilot CLI. Gemini CLI reads the Digest from
  the extension, without this file.
- `gate`: `remind` or `block`.

An error in a settings file shows as a message in the session. A
`.skinsuit.json` in a project can add text to the context of the model, like
the `CLAUDE.md` of the project. Its paths must stay in its folder, so read the
file before you open a project that you do not trust.

## Add a language

A language is one ban file: its stopwords, and the ban families of its tells.
To write one:

1. Copy `skills/skinsuit/scripts/bans/fr.json` to a file named after the code
   of the language, such as `es.json`.
2. Set `lang` to that code. Replace `stopwords` with about 50 common function
   words of the language, which `lang.py` counts to detect it.
3. Write the families. Each one has `lang` set to the code, a `phrasing` in
   the language, and its regular expressions in `patterns`.

For your own use, list the file under `bans` in your settings. To add it to
skinsuit, put it in `skills/skinsuit/scripts/bans/`, which every part of
skinsuit reads. Then run the checks:

```sh
python3 scripts/compile_digest.py
python3 evals/run.py corpus
python3 -m unittest discover -s tests
```

A family blocks only when a corpus measures its false hits. Without a corpus,
set no `block` key, and the family only reminds. To add a corpus, put texts
written by people under `evals/corpus/es-*.txt`, and list each one with its
license in `evals/corpus/SOURCES.md`. The parser checks for readable sentences
run on English only.

## Check a draft

```sh
python3 skills/skinsuit/scripts/check.py draft.md
python3 skills/skinsuit/scripts/check.py path/to/repo docs
```

The first form checks files. The second checks the tracked Markdown of a git
repo, limited to the paths after it. The command prints each hit with its line,
and it exits 1 on a hit. Run it with `--help` for the other options.

The regex bans need nothing but Python. The parser checks for readable
sentences also need spaCy, its `en_core_web_trf` model, NLTK WordNet and
markdown-it-py:

```sh
pip install -r skills/skinsuit/scripts/requirements-parser.txt
python3 -m spacy download en_core_web_trf
python3 -m nltk.downloader wordnet
```

## The values

The caps are 180 words per block and 25 words per sentence. The skill bans
every em dash.

## Tests

```sh
python3 -m unittest discover -s tests
python3 evals/run.py static
python3 scripts/compile_digest.py --check
python3 evals/run.py corpus
```

CI runs these four. The behavioral evals and the build of the Reading test
call the claude CLI, so they spend tokens, and they refuse to run in CI. See
`evals/README.md`.

## Credits

The catalog of tells draws on
[Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
by WikiProject AI Cleanup, and on
[blader/humanizer](https://github.com/blader/humanizer) v4.0.0, under the MIT
license. The parser checks follow Clark, Martin and Mahowald,
[Why is AI-generated language so hard to understand?](https://arxiv.org/html/2610.29162v1)
(arXiv 2610.29162). The corpus has Python PEPs and articles of the French
Wikipedia (`evals/corpus/SOURCES.md`).

## See also

- [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman), a skill
  for terse answers with fewer output tokens.
- El Attar, Dönmez, Maurer and Falenska,
  [A Systematic Analysis of Linguistic Features in AI-Generated English Text Detection Across Domains and Models](https://arxiv.org/abs/2606.04177)
  (arXiv 2606.04177).

## License

MIT. See `LICENSE.txt`. The French files of `evals/corpus/` are under CC BY-SA
3.0.
