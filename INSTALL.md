# Install skinsuit

The [README](README.md#install) has the steps for Claude Code, Codex CLI and
Antigravity. This file has the steps for the other hosts.

| Host | Skill | Digest | Gate |
|---|---|---|---|
| Claude Code | yes | yes | yes |
| Codex CLI | yes | yes | yes |
| Antigravity | yes | yes | yes |
| Gemini CLI | yes | yes | yes |
| Cursor | no | yes | no |
| Copilot CLI | no | yes | no |
| Claude apps | no | yes, by hand | no |

The hooks of Cursor and Copilot CLI cannot add a reminder to a prompt, so
these hosts get the Digest only. Each `install` command takes `--remove`,
which gives back the file as it was before the install.

## Gemini CLI

The extension has the Digest and the hooks of the Gate, which run the
executable of your platform. The Gate checks the replies and the Markdown
lines that `write_file` and `replace` add. The latest release has one asset for each
platform, and `gemini extensions update` updates the Gate too. According to
the site of Gemini CLI, Antigravity CLI replaced it on 18 June 2026. The hooks
start no install of the parser, so fetch it by hand with the executable in the
folder of the extension (`skinsuit.exe` on Windows).

```sh
gemini extensions install https://github.com/tresbientech/skinsuit
~/.gemini/extensions/skinsuit/executables/<target>/skinsuit parser fetch
```

An install older than this release put hooks in `~/.gemini/settings.json`.
Remove them once:

```sh
~/.gemini/extensions/skinsuit/executables/<target>/skinsuit install gemini --remove
```

## Cursor

The installer writes the rule `.cursor/rules/skinsuit.mdc` in one project.
Cursor applies it to every chat of that project. The branch `dist` has no
history, so clone it again at each update.

```sh
git clone --depth 1 -b dist https://github.com/tresbientech/skinsuit
skinsuit/executables/<target>/skinsuit install cursor --project path/to/project
```

## Copilot CLI

The installer adds the Digest to `~/.copilot/copilot-instructions.md`, between
two marker lines. It honors `COPILOT_HOME`. Clone `dist` again at each update.

```sh
git clone --depth 1 -b dist https://github.com/tresbientech/skinsuit
skinsuit/executables/<target>/skinsuit install copilot
```

`<target>` is `$(uname -s)-$(uname -m)`, or `Windows_NT-x86_64` on Windows,
where the program is `skinsuit.exe`.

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
