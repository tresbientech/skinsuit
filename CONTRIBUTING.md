# Contribute to skinsuit

## Branches

The work happens on the branch `dev`, so send pull requests to `dev`. The
branch `main` has only the files that the hosts install, and every host
installs from it.

Start each branch from `dev`. Never commit to `main`: the workflow replaces
the whole tree of `main` at the next push of `dev`, so a commit made there
by hand disappears.

## Run the checks

```sh
python3 -m unittest discover -s tests
python3 evals/run.py static
python3 scripts/compile_digest.py --check
python3 evals/run.py corpus
```

CI runs these four. The Behavioral tests call the codex, vibe and claude
CLIs, and the build of the Reading test calls the claude CLI. So they spend
tokens, and they refuse to run in CI. See `evals/README.md`.

## Add a language

The section "Add a language" of the [README](README.md#add-a-language) has the
steps to write a ban file. To add it to skinsuit, put it in
`skills/skinsuit/scripts/bans/`, which every part of skinsuit reads. Then run
these checks:

```sh
python3 scripts/compile_digest.py
python3 evals/run.py corpus
python3 -m unittest discover -s tests
```

A family can block only when a corpus measures its false hits. The shipped
families set `block` when `python3 evals/run.py corpus` measures one hit per
10,000 words or less in text written by people. Without a corpus, set no
`block` key, and the family only reminds.

To add a corpus, put texts written by people under `evals/corpus/es-*.txt`.
List each one with its license in `evals/corpus/SOURCES.md`.

## Ship a change

After each push to `dev`, the workflow runs the tests. When they pass on the
tip of `dev`, it copies the files that `scripts/ship.py` lists onto `main`.
Add a new file that the hosts need to the list in `ship.py`, or no host
installs it.

To release a version:

1. Set the new version in `.claude-plugin/plugin.json`,
   `.codex-plugin/plugin.json` and `gemini-extension.json`.
2. Push `dev`, and wait for the workflow to pass.
3. Tag that commit `vX.Y.Z` and push the tag.

The workflow then creates the GitHub release with `skinsuit.tar.gz`, the
files of `main`, which Gemini CLI installs.
