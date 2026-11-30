# skinsuit

An agent skill for plain, factual English. It has the
rules, a catalog of the patterns that mark text as written by a model, and a
checker for Markdown.

The skill covers issue summaries and comments, the descriptions of merge
requests, change records, commit messages, docs and code comments.

## Install

In Claude Code:

```text
/plugin marketplace add tresbientech/skinsuit
/plugin install skinsuit@skinsuit
```

For Codex, Gemini CLI and other agents, use the Skills CLI:

```sh
npx skills add tresbientech/skinsuit --global --agent '*'
```

For any other agent, copy `skills/skinsuit` into its folder of skills.

## Check a draft

```sh
python3 skills/skinsuit/scripts/check.py draft.md
python3 skills/skinsuit/scripts/check.py path/to/repo docs
```

The first form checks files. The second checks the tracked Markdown of a git
repo, limited to the paths after it. The command prints each hit with its line,
and it exits 1 on a hit. Run it with `--help` for the other options.

The regex bans need Python 3.9 or later and nothing else. The parser checks for
readable sentences also need spaCy, its `en_core_web_trf` model, NLTK WordNet
and markdown-it-py:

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
```

The static evals check the shape of `SKILL.md`. The behavioral evals ask the
claude CLI to write five texts with the skill loaded, then grade the answers.
They spend tokens, so run them by hand, and CI never runs them:

```sh
python3 evals/run.py behavioral --out /tmp/skinsuit-answers
```

## Credits

The catalog of tells draws on
[Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)
by WikiProject AI Cleanup, and on
[blader/humanizer](https://github.com/blader/humanizer) v4.0.0, under the MIT
license. The parser checks follow Clark, Martin and Mahowald (arXiv
2610.29162).

## License

GPL-2.0-or-later. See `LICENSE.txt`.
