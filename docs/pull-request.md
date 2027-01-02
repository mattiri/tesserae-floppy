# Submission to the community catalog

The widget is submitted to the Tesserae community catalog
([dmellok/tesserae-widgets](https://github.com/dmellok/tesserae-widgets)):
[pull request #275](https://github.com/dmellok/tesserae-widgets/pull/275),
opened on 2 January 2027 for 0.1.1. Whether it is accepted is open.
This page holds what the pull request needs.

## What is ready

1. The GitHub repository `mattiri/tesserae-floppy` is public. The catalog
   downloads the source archive of a release from there.
2. Version 0.1.1 is tagged (`v0.1.1`) and has a GitHub release with notes.
3. The checksum of the archive of that tag is in
   [`catalog-entry.json`](catalog-entry.json), with the entry for `widgets.json`:

   ```sh
   curl -sL https://github.com/mattiri/tesserae-floppy/archive/refs/tags/v0.1.1.tar.gz \
     | shasum -a 256
   ```

4. The archive was checked. It is what Tesserae installs: `plugin.json` is at
   the root of the archive's single top-level folder, and `tests/`, `tools/`,
   `docs/`, `screenshots/` and `preview/` are not in it (`.gitattributes`
   keeps them out).
5. `plugin.json` validates against the host's `plugin.schema.json`; both
   languages carry the same keys.
6. The screenshots are in this repository under `docs/screenshots/`:
   `lg.png` for the Browse page and `extra-1.png` to `extra-4.png` for the
   carousel. They show the invented Floppy of the tests, not a real library.

## What is left to do

Nothing for the first submission: the widget has been seen on a real e-ink
panel (on 2 January 2027), and the pull request is open.

To open or update the pull request in `tesserae-widgets`, take:
  - the entry from `catalog-entry.json` in `widgets.json`,
  - `screenshots/floppy_media/lg.png` and `extra-1.png` to `extra-4.png` from
    `docs/screenshots/`,
  - the text below,
  - and the catalog's check (`validate.yml`) run on the entry:
    `tools/validate_catalog_entry.py` is that check reduced to this widget;
    it is run from the root of a catalog checkout (see its first lines). It
    passed for 0.1.1 on 2 January 2027.
- The widget needs `network:*`, because the Floppy address is the user's own
  and covers come from whatever host Floppy names. The catalog's check flags
  that; the section *Networking + settings* below says why.

The main copy of the repository is on a private Forgejo server
(`tesserae/tesserae-floppy`). GitHub receives every commit and tag from there
by a push from the working copy, as long as the server refuses to mirror to
outside addresses.

## For a later version

Raise the version in `plugin.json` and describe the change in `CHANGELOG.md`.
Commit, push to Forgejo and to GitHub, tag the version, take the checksum of
its archive, and enter both in `catalog-entry.json`. Make a GitHub release by
hand after each tag, with this version's part of `CHANGELOG.md` as its notes:

```sh
gh release create vX.Y.Z --repo mattiri/tesserae-floppy --title vX.Y.Z \
  --notes-file <this version's part of CHANGELOG.md> --verify-tag
```

The catalog installs the archive of the tag, which a release does not change.
Then open (or update) a pull request in `tesserae-widgets` that changes the
entry and, if the widget changed, the screenshots.

## Stability

By the definitions in Tesserae's *Widget stability tiers* this is a
**best-effort** widget: it depends on the user's own Floppy instance and on
an interface Floppy documents in its running app (`/api/schema/`). Floppy is
under active development; a new version may change an answer, and the widget
follows with a new version.

## Text for the pull request

### What's new

*Floppy, Media*: what you last played in your own Floppy, and a pick from the
titles you track there, on an e-ink panel.

- **Recently played**: the newest entries of the history for the media chosen
  in the cell: music, films, series episodes, podcasts, books, comics, video
  games, board games, anime. A track heard twice, several episodes of a show
  in a row or a podcast episode heard in several sittings is one entry that
  says how many.
- **Random picks from the library** and **Pick of the day**: titles from the
  entries tracked in Floppy, for the media chosen: music albums (at most one
  per artist), films, series, podcasts, books, comics, video and board games,
  anime. Narrowed by status, release type and rating. The choice holds for a
  day, an hour or until the next refresh, as chosen, so a panel that
  refreshes often doesn't get a new answer every time.
- **Most played**: Floppy's statistics of the most played artists or albums
  of a week, a month, the year or all time.
- Layouts: a list, a cover wall, or one large cover with a list beside it. An
  xs cell shows one entry.
- Covers are fetched on the Tesserae server, turned into small grey pictures
  and cached; the panel never talks to Floppy, and the token stays on the
  server.
- English and German. Shows made-up examples until Floppy's address and token
  are entered.

### Relationship to other work

Written for this widget; no code is taken from another widget or app. It
speaks to [Floppy](https://github.com/dannyvfilms/Floppy), a self-hosted media
tracker (AGPL-3.0), and only reads from it.

### Networking + settings

`requires` is `["network:*", "settings:plugin"]`.

- `network:*`: the Floppy address is the user's own (usually on their LAN),
  and covers are fetched from whatever host Floppy names for a title: a cover
  archive, a film database, a podcast host or Floppy itself. So the hosts
  cannot be listed ahead of time.
- `settings:plugin`: the Floppy address and the API token, entered under
  Settings → Plugins. The token is a secret setting; it is sent only to the
  Floppy address the user entered, as `Authorization: Bearer` (Floppy's own
  routes) or `Authorization: Token` (its ListenBrainz-shaped statistics
  routes, which insist on that header).
- The widget writes only inside its data folder (`data/plugins/floppy_media/`):
  cached answers, cached covers, and the Floppy user name that belongs to the
  token (read once a day from `/apis/listenbrainz/1/validate-token/`).
- The widget never writes to Floppy. It reads `/api/v1/history/`,
  `/api/v1/music/albums/`, `/api/v1/media/<type>/`, `/api/v1/podcasts/shows/`
  and the statistics routes under `/apis/listenbrainz/1/stats/user/<name>/`.
- Nothing about the user's library leaves the server except towards the panel
  it is shown on.

### Colours

Strict tokens. The widget paints from the Spectra semantic tokens only; covers
are grey JPEGs that the host quantises with the rest of the cell.

### Testing

- `tests/test_server.py`: 53 checks without internet, against a stand-in for
  Floppy (54 with Pillow available, which adds the covers). They cover the
  history and its folding of repeats, the media filter, the library draw and
  its filters on forty different days (so a cell never shows fewer titles
  than asked for), that the same day gives the same picks and another cell
  other ones, the statistics, the demo payload, an unreachable Floppy (the
  last answer, marked outdated) and a refused token.
- `plugin.json` validates against the host's `plugin.schema.json`; the host's
  loader reads the widget without a complaint.
- Read against a real Floppy (v26.12) with a long history, and drawn by the
  host in four cell sizes, and seen on a real e-ink panel.

### Checklist

- [x] `widgets.json` updated with the entry.
- [x] `screenshots/floppy_media/lg.png` and four carousel shots present.
- [x] Tarball URL and sha256 in the `release` block verified locally.
- [x] `plugin.json` validates against the host plugin schema.
- [x] The networking section above says what the widget needs and why.
