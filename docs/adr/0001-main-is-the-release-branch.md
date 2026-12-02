# main is the release branch, dev is the work branch

Claude Code, Codex CLI and Gemini CLI install skinsuit from the default branch
of the repo, and each of them copies the whole tree. So `main` has only the
files that run on a user's machine, and the work happens on `dev`. A workflow
copies the files that `scripts/ship.py` lists from each green push of `dev`
onto `main`, and a version tag makes a GitHub release for Gemini CLI.

## Considered options

- A subfolder for the plugin, with the marketplace pointed at it. Claude Code
  would copy only that folder to its cache, but its marketplace clone and
  Gemini CLI would still get the whole repo, unless each user passes
  `--sparse`.
- A release branch with another name, and `main` kept as the work branch.
  Every install command would need the name of that branch, and existing users
  would keep the whole tree.

## Consequences

- GitHub opens a pull request against `main` by default, so contributors must
  pick `dev`.
- `main` has no workflow file. A maintainer pushes the first trim of `main`,
  because GitHub refuses a push from the workflow token that deletes a workflow
  file.
