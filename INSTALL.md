# Install skinsuit

The [README](README.md#install) has the steps for Claude Code and Codex CLI.
This file has the steps for the other hosts.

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

## Gemini CLI

The extension has the Digest. The installer adds the hooks of the Gate to
`~/.gemini/settings.json`. The hooks run the scripts in the folder of the
extension, so `gemini extensions update` updates the Gate too. According to
the site of Gemini CLI, Antigravity CLI replaced it on 18 June 2026. The hooks
of Gemini CLI start no install of the parser, so the last command below
installs it.

```sh
gemini extensions install https://github.com/tresbientech/skinsuit
python3 ~/.gemini/extensions/skinsuit/skills/skinsuit/scripts/install.py gemini
python3 ~/.gemini/extensions/skinsuit/skills/skinsuit/scripts/parser_env.py install
```

If your hooks run from a clone of the repo, run the second command again. It
replaces the path of the hooks, and you can then delete the clone.

## Cursor

The installer writes the rule `.cursor/rules/skinsuit.mdc` in one project.
Cursor applies it to every chat of that project.

```sh
git clone https://github.com/tresbientech/skinsuit
python3 skinsuit/skills/skinsuit/scripts/install.py cursor --project path/to/project
```

## Copilot CLI

The installer adds the Digest to `~/.copilot/copilot-instructions.md`, between
two marker lines. It honors `COPILOT_HOME`.

```sh
git clone https://github.com/tresbientech/skinsuit
python3 skinsuit/skills/skinsuit/scripts/install.py copilot
```

## Claude apps

Paste the text of `skills/skinsuit/digest.md` into the personal preferences in
the settings of the Claude apps.

## Other agents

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
