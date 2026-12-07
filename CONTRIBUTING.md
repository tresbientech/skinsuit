# Contribute to skinsuit

## Branches

The work happens on the branch `dev`, so send pull requests to `dev`. The
tag job writes two branches, and a push of `dev` publishes nothing:

- `dist` is the plugin with its executables, as one commit with no parent.
  Claude Code, Codex CLI and Antigravity install from it.
- `main` has the text files and the catalogs that point at `dist`.

Start each branch from `dev`. Never commit to `dist` or `main`: the tag job
replaces `dist` and adds to `main` at each release, and a commit made there by
hand is lost or conflicts.

## Run the checks

```sh
python3 -m unittest discover -s tests
python3 evals/run.py static
python3 scripts/compile_digest.py --check
python3 evals/run.py corpus
python3 scripts/sync_markers.py --check
```

CI runs these five. The last one needs the network. The Behavioral tests call the codex, vibe and claude
CLIs, and the build of the Reading test calls the claude CLI. So they spend
tokens, and they refuse to run in CI. See `evals/README.md`.

## Take a release of the marker lists

The marker lists come from the repo
[SlopMarkers](https://github.com/tresbientech/SlopMarkers). Send a change of a
list there. To take one of its releases, run the sync with its tag:

```sh
python3 scripts/sync_markers.py 2026.12.03
```

The sync replaces `skills/skinsuit/scripts/markers/` with the release and
writes the Digest again. Run the checks, then commit the copy. Leave the copy
as the sync wrote it: `scripts/sync_markers.py --check` fails when the copy
differs from its release.

## Add a language

The section "Add a language" of the [README](README.md#add-a-language) has the
steps to write the stopword file and the marker lists. Put the stopword file in
`skills/skinsuit/scripts/stopwords/`, and send the marker lists to SlopMarkers.
After its release, take the release with the sync. Then run these checks:

```sh
python3 scripts/compile_digest.py
python3 evals/run.py corpus
python3 -m unittest discover -s tests
```

A family can block only when a corpus measures its false hits. The shipped
families set `! Block: true` when `python3 evals/run.py corpus` measures one
hit per 10,000 words or less in text written by people. Without a corpus,
write no `! Block:` line, and the family only reminds.

To add a corpus, put texts written by people under `evals/corpus/es-*.txt`.
List each one with its license in `evals/corpus/SOURCES.md`.

## Publish the data of the Behavioral tests

The answers and verdicts go to the dataset
[tresbientech/skinsuit-behavioral-tests](https://huggingface.co/datasets/tresbientech/skinsuit-behavioral-tests)
on Hugging Face, under CC BY 4.0. The repo has no run data, so
`evals/README.md` links one revision of the dataset. To publish a new round:

1. Run `python3 evals/run.py behavioral --out DIR`. Give each arm as a file
   with a name that is new to the dataset, such as `current-2027-01.md`, because
   `arms/` has one file per name.
2. Download the dataset:
   `hf download tresbientech/skinsuit-behavioral-tests --repo-type dataset --local-dir COPY`.
3. Add the run with
   `python3 scripts/make_dataset.py COPY DIR --name NAME --about TEXT --arm FILE`.
   The script checks the rubric items against `evals/cases.json`, copies the
   rows and the arm files, and adds the folder to `manifest.json`.
4. Add the result of the run against the **Margins** to the table in `COPY/README.md`.
5. Upload the copy with
   `hf upload tresbientech/skinsuit-behavioral-tests COPY . --repo-type dataset`.
   The token must belong to a member of the tresbientech organization.
6. Put the new revision in the link and in the `hf download` command of
   `evals/README.md`.

## Ship a change

A push of `dev` runs the tests and builds the executables, and publishes
nothing. When the hosts need a new file, add it to the list in `scripts/ship.py`.
Otherwise no host installs it.

The executables run on the Python version in `.github/workflows/test.yml`. When that version changes, run `scripts/write_marks.py` with the new
Python, so that `marks.py` has the marks of its Unicode version.

To release a version:

1. Set the new version in `.claude-plugin/plugin.json`,
   `.codex-plugin/plugin.json`, `.antigravity-plugin/plugin.json` and
   `gemini-extension.json`.
2. Push `dev`, and wait for the workflow to pass.
3. Tag that commit `vX.Y.Z` and push the tag.

The tag job publishes the runtimes if their releases are new, and creates the
release `vX.Y.Z` with one asset for each platform of Gemini CLI. When no newer
version exists, it then writes `dist` first and `main` after it.

After a failed tag run, use "Re-run failed jobs" and never "Re-run all jobs".
A full rerun builds new executables. Their bytes differ from the bytes of the first
attempt, so a published release has assets that no longer match. If that happens,
delete the release by hand and use "Re-run failed jobs".

A new model has its own release. Push a tag `model-*` so that `model.yml`
publishes it, then copy the id and the SHA-256 into `MODEL_ID` and
`MODEL_SHA256` at the top of `.github/workflows/test.yml`. Run the comparison of
issue #5 once for each model id.
