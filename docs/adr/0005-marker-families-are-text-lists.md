# Each marker family is a text list, not a JSON object of regexes

ADR 0006 moved the lists to the repo SlopMarkers. The paths below are those of
the copy in skinsuit.

Each marker family was a JSON object, and its patterns were regular expressions.
Adding a word required an edit to a long alternation, such as the one of
`banned-vocab`. A marketing reply got 8 hits, and 12 of its words were in no
family.

## Decision

- Each family is one UTF-8 text file in `skills/skinsuit/scripts/markers/<lang>/`.
  The language is the folder name. For a list of the user, it is the key in
  the settings file. A header of `! Key: value` lines has the name, the phrasing, the
  `Block` flag and the `Match` and `Clean` fixtures. A `! Lang:` line is an
  error.
- A family is its name and its language: `em-dash` has one list in `en/` and
  one in `fr/`. A setting uses the bare name and covers every language of that
  name.
- Each line after the header is one entry. A plain line is a word or a phrase,
  with `*` for letters and combining marks. A line between slashes is a Python
  regex.
- A line `@@entry` is an exception, and a `! Source:` line credits the entries
  after it to a source and its license.
- `en.json` and `fr.json` went: the stopwords are one text file per language
  in `skills/skinsuit/scripts/stopwords/`.

## Considered options

- A JSON family that points at a word list. Each family needs two files,
  and the regexes stay in JSON.
- Vale. Its engine is RE2, which has no lookaround, and 8 of the 16 English
  families use lookarounds.
- An adblock engine (`adblock` 0.6.0, `adblockparser` 0.7). Both match URLs.
  They return no span of the hit and have no word boundaries.

## Consequences

- The JSON form of a family went at once, with no warning. On 2026-12-03 the
  owner ruled that no user had a family in JSON.
- The Digest comes from the headers of the lists, one line per list as
  `` - `name` [lang]: phrasing ``, in the order of name, then language.
- A phrase matches across a line break. That added one hit to
  `vague-connection` in the corpus: 3 hits per 54,790 words in place of 2.
- A family that needs a lookaround, an anchor or a character class stays a
  `/regex/` line.

## Amendments

- 2026-12-05: since release `2026.12.05` of SlopMarkers, a header can also have
  `Group` and `Group phrasing`. A key of `families` can be the id of a group,
  and it then covers every family of that group (issue #14).
