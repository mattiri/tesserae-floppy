# Changelog

## 0.1.1 (2. Januar 2027)

- **Random picks from the library**: a cell could show fewer titles than
  asked for on some days, when a later try landed on titles that were
  already chosen (two films instead of three, for example). While places
  are open, every medium now asks for more than is open and tries again,
  until the places are filled or a try adds nothing.
- Tests: the stand-in's status codes now follow Floppy's own (2 is
  “Paused”, 3 is “Completed”), which puts right a check that failed on
  some days. The library views are now checked on forty different days.

## 0.1.0 (28. Dezember 2026)

First version.

- **Zuletzt gespielt**: the newest plays from Floppy's history, for the
  media chosen in the cell (music, films, series episodes, podcasts, books,
  comics, video games, board games, anime). A track heard twice, several
  episodes of one show or a podcast episode heard in several sittings is one
  entry that says how many.
- **Zufällige Auswahl aus der Bibliothek** and **Tipp des Tages**: titles
  from the entries tracked in Floppy: music albums (one per artist), films,
  series, podcasts, books, comics, video and board games, anime, chosen per
  cell; narrowed by status, release type and rating. The choice holds for a
  day, an hour or until the next refresh, as chosen.
- **Meistgespielt**: Floppy's statistics of the most played artists or
  albums, for a week, a month, the year or all time.
- Layouts: list, cover wall, one large cover with a list beside it; an xs
  cell and the "now" fragment show one entry alone.
- Covers are fetched on the server, turned into small grey JPEGs and cached;
  the Floppy token stays on the server.
