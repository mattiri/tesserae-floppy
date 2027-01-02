# Floppy, Media — a widget for Tesserae

Shows on an e-ink panel what was last played in [Floppy](https://github.com/dannyvfilms/Floppy), or picks titles from it: as a record, and as a suggestion of what to enjoy next.

Four views, chosen per cell:

| Show | Content |
|---|---|
| **Recently played** | the newest entries of the history, for the media chosen (music, films, series episodes, podcasts, books, comics, video games, board games, anime) |
| **Random picks from the library** | titles among the entries tracked in Floppy: music albums (at most one per artist), films, series, podcasts, books, comics, video and board games, anime |
| **Pick of the day** | one title, large, with its cover, year, status and genres; with music only it is called “Album of the day” |
| **Most played** | Floppy's statistics: the most played artists or albums of a week, month, year or all time |

A layout (list, cover wall, one large cover with a list beside it) and further options go with them; the list is below.

## Pictures

Drawn by Tesserae with the invented titles of the widget's tests.

| Recently played | From your library, one large with a list |
|---|---|
| ![Recently played: a list of five entries with their covers, artists and times](docs/screenshots/lg.png) | ![From your library: one large cover with a book, and a list beneath](docs/screenshots/extra-1.png) |

| From your library, covers | Pick of the day | Most played |
|---|---|---|
| ![From your library: six covers in two rows, each with title and artist](docs/screenshots/extra-2.png) | ![Pick of the day: one film with its cover, genres and year](docs/screenshots/extra-3.png) | ![Top artists: two artists with bars for their number of plays](docs/screenshots/extra-4.png) |

## Setting up

1. Install the widget: in Tesserae under **Widgets → Browse catalog**, search for “Floppy, Media” and choose **Install**. Until it is listed there, upload `floppy_media.zip` under **Widgets → Upload widget** (built by `python3 tools/build_zip.py`).
2. In Tesserae under **Settings → Plugins → Floppy, Media**, enter the Floppy address (for example `http://floppy.local:8001`) and the API token. The token is in Floppy under **Settings → Access & Tokens → API Token**.
3. Place the widget on a dashboard and set up the cell.

While address and token are missing, the widget shows made-up examples.

The widget only reads. It changes nothing in Floppy and uses the same token its other interfaces use.

## Cell options

| Option | Applies to | Meaning |
|---|---|---|
| **Show** | all | which of the four views |
| **Media** | Recently played | which kinds of media the list carries. Default: music, films, series episodes, podcasts |
| **Layout** | all | list, covers, one large with a list below, or automatic by cell size |
| **How many** | all | the number of entries; Album of the day always shows one |
| **New choice** | the library views | daily, hourly or on every refresh. Daily is the default, so that the panel doesn't show other albums on every refresh |
| **Media** (under the picks) | the library views | which media the picks come from; with several, each place is drawn from one of them in turn. Default: music albums, films, series, books, podcasts |
| **Status** | the library views | only titles with this status in Floppy (no effect on podcasts, which have none). “Planning” makes the widget a to-listen list |
| **Release type** | the library views | for music albums: albums, singles or EPs |
| **Only titles with a cover** | the library views | leaves out titles Floppy has no cover for. Without it they can still appear; among the titles read, those with a cover are preferred (not for podcasts, most of which have none) |
| **Rated at least** (under More options) | the library views | only titles scored this high or higher |
| **Ranking**, **Period** | Most played | artists or albums; week, month, year or all time |
| **Title** (under More options) | all | replaces the heading |

## Good to know

- **The choice holds.** On “daily”, the draw depends on the date; two cells with the same settings still pick different albums, and “hourly” brings a new one every hour.
- **The library means the tracked entries.** For music, Floppy creates an entry for every album of an artist as soon as the discography is loaded. So it often holds far more albums than were curated by hand; the status and the rating narrow it down. A medium with a small library (a dozen books, say) hands places it cannot fill on to the others.
- **Podcasts** are drawn as shows, not as single episodes.
- **Covers** are loaded by the Tesserae server, turned into small grey pictures and kept in the widget's data folder. For them, the panel asks neither Floppy nor a cover site.
- **All time** in “Most played” takes longer the first time with a long listening history with a long listening history of tens of thousands of plays (about 20 seconds then). The widget keeps the result for an hour; the “year” and “month” periods answer in under a second. Until the statistics are in, the cell may show a timeout on the first build and the result on the next.
- **Pick of the day** changes at midnight, local time of the Tesserae server.
- When Floppy can't be reached, the widget shows the last load and marks it as outdated.
- Tested against Floppy v26.12 (December 2026) with the interfaces `/api/v1/history/`, `/api/v1/music/albums/`, `/api/v1/media/<type>/`, `/api/v1/podcasts/shows/` and the statistics routes under `/apis/listenbrainz/1/stats/user/…`. Should Floppy change its answers, the widget follows with a new version.

## Developing

- `python3 tests/test_server.py` checks the server against a stand-in for Floppy, without network.
- `python3 tools/preview.py --options '{"mode": "pick"}' --locale de` draws the widget in Chrome: with the manifest's sample data (`--sample`, the default), with the demo (`--demo`), or with a real Floppy (address and token as JSON in the environment variable `FLOPPY_SETTINGS`, so the token doesn't show in a process list). Covers need Pillow, which Tesserae brings along; the script is best run with the interpreter of a Tesserae checkout.
- `python3 tools/build_zip.py` builds `floppy_media.zip`.

## Licence

AGPL-3.0-or-later, see `LICENSE`.
