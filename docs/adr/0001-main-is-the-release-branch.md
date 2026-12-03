# main is the release branch, dev is the work branch

Superseded by [0004](0004-dist-is-the-plugin-and-main-has-the-text.md).

Claude Code, Codex CLI and Gemini CLI install skinsuit from the default branch
of the repo, and each of them copies the whole tree. So `main` has only the
files that the hosts install, and the work happens on `dev`. A workflow
copies the files that `scripts/ship.py` lists from each green push of `dev`
onto `main`, and a version tag makes a GitHub release for Gemini CLI.

## Considered options

- A subfolder for the plugin, with the marketplace pointed at it. Claude Code
  would copy only that folder to its cache, but its marketplace clone and
  Gemini CLI would still get the whole repo, unless each install passes
  `--sparse`.
- A release branch with another name, and `main` kept as the work branch.
  Every install command would need the name of that branch, and existing
  installs would keep the whole tree.

## Consequences

- The history of `main` continues from `a0999a6`, with no force push.
- GitHub opens a pull request against `main` by default, so contributors must
  pick `dev`.
- `main` has no workflow file, so no workflow runs on a push to `main`.
