# The marker lists live in SlopMarkers

The marker lists were in `skills/skinsuit/scripts/markers/`. The owner publishes
them so that other tools can reuse them, as ad blockers reuse filter lists. The
lists of EasyList, uBlock Origin, AdGuard and HaGeZi each have a repo of their
own, with a header in each list and a release per version.

## Decision

- The repo `tresbientech/SlopMarkers` has the lists in `markers/<lang>/<family>.txt`,
  with their history from skinsuit. Changes of a list go there.
- Each list has the header lines of a filter list for ad blockers: `Homepage`,
  `License`, `Issues`, `Version` and `Last modified`. The reader of skinsuit
  skips them.
- A date tag, such as `2026.12.03`, publishes a release. Its workflow fills
  `%version%` and `%timestamp%` and publishes `slopmarkers-<tag>.tar.gz`.
- skinsuit ships a copy of one release in `skills/skinsuit/scripts/markers/`,
  so that the hook runs offline. A maintainer runs
  `scripts/sync_markers.py TAG` by hand, and the script writes the copy and the
  Digest.
- In CI, `scripts/sync_markers.py --check` fails when the copy differs from the
  release that its `! Version:` lines name.
- SlopMarkers needs no part of skinsuit. Its README has the format, and its
  CI runs a lint in standard-library Python: the header keys, the regexes, and
  the credit lines that the static check S14 of skinsuit checked before.
- skinsuit tests the `Match` and `Clean` lines and the corpus on the copy, at
  each sync.
- SlopMarkers is under GPL-3.0-or-later. The copy in skinsuit is under that license too,
  with its text in `markers/LICENSES/slopmarkers.txt`. The rest of skinsuit is MIT.
- The entries written for SlopMarkers itself have the credit
  `! Source: slopmarkers`.
- The stopwords stay in skinsuit.

## Considered options

- skinsuit stays the source, and a workflow pushes the lists to SlopMarkers.
  A pull request to SlopMarkers could not be merged there.
- A git submodule. A plugin install may clone without submodules, and the hook
  then finds no lists.
- One built file per language, as EasyList builds one per list. No tool reads
  a file with several families.
- The CI of SlopMarkers clones skinsuit and runs its tests and corpus on the
  lists. That ties the lists to one reader. The EasyList and AdGuard teams
  lint only the syntax in their list repos, with FOP and aglint.
- MIT for SlopMarkers. The owner chose GPL-3.0-or-later. GPL-3.0 is the license of the lists of
  uBlock Origin, AdGuard and HaGeZi.

## Consequences

- A change of a list takes two steps: a release of SlopMarkers, then a sync
  commit in skinsuit.
- A changed `! Phrasing:` line changes the Digest of skinsuit at the sync.
- Each release changes the header of every list, so the diff of a sync has
  every list in it.
- The CI of skinsuit downloads the release from GitHub, so it needs the network.
