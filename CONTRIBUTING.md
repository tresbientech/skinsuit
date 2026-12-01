# Contribute to skinsuit

## Branches

The work happens on the branch `dev`, so send pull requests to `dev`. The
branch `main` has only the files that run on a user's machine, and every host
installs from it.

## Run the checks

```sh
python3 -m unittest discover -s tests
python3 evals/run.py static
python3 scripts/compile_digest.py --check
python3 evals/run.py corpus
```

CI runs these four. The behavioral evals and the build of the Reading test
call the claude CLI, so they spend tokens, and they refuse to run in CI. See
`evals/README.md`.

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
