# dist is the plugin, main has the text files

Claude Code and Codex CLI install from the branch `dist`, and each of them
copies the whole tree. The tag job rebuilds `dist` at each release as one
commit with no parent. It holds the files that `scripts/ship.py` lists, the
parser file `parser.json` and the frozen executables of the five targets.
The branch keeps no history, so a fresh clone is small.

The branch `main` has the text files: the same list without any `.py` file,
and the catalogs that point at `dist`. The tag job writes `dist` first, then
`main`, so the catalogs never point at a tree that is not there yet. A tag with
a newer version on the remote skips both writes.

Gemini CLI installs the asset of its platform from the latest version release.
Each asset is the `dist` tree with the executables of one target and the file
`hooks/hooks.json`, which exists in the assets only.

This replaces [0001](0001-main-is-the-release-branch.md).

## Considered options

- Executables committed on `main`. Each release would add
  binaries to its history.
- Executables downloaded at the first session, as the parser is. The hooks
  would need a program to run before the download, so the hooks could not run
  on the first session.

## Consequences

- A push of `dev` publishes nothing: only a tag writes a branch or a release.
- An update of Cursor or Copilot CLI is a fresh clone of `dist`.
- The history of `main` continues from its last commit, with no force push.
  `dist` is force-pushed, because each commit has no parent.
- The shipped trees have no symlinks. The pack of the executable folders
  copies the target of each link, and `scripts/release.py check` fails on any
  link in `dist` or in an asset.

## Amendments

- `install gemini --remove` stays, for installs that wrote hooks into the
  settings of Gemini CLI before the extension. It removes those entries and
  prints that nothing was found when no entry matches.
- A run of a branch builds a preview `parser.json` and keeps it as a workflow
  artifact. Only the tag publishes the file.
