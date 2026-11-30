# Evals

`run.py` has two modes. It needs Python 3.9 or later and nothing else.

## Static

```sh
python3 evals/run.py static
```

Nine checks from `static-checks.json` cover `SKILL.md`: the file, its
frontmatter in strict YAML, the main sections, the pointers to
`references/surfaces.md` and to the checker, and the limit of 150 lines. CI
runs this mode.

## Behavioral

```sh
python3 evals/run.py behavioral [--model MODEL] [--out DIR]
```

Each case of `cases.json` sends `SKILL.md`, the files in `references/` and the
case input to `claude -p`. An answer passes when the bans of
`scripts/bans.json` find nothing in it, when it has each fact of the case, and
when it has none of the forbidden words. `--out` saves the answers.

This mode spends the tokens of the operator. It exits with an error when the
`CI` variable is set, so a workflow cannot run it.
