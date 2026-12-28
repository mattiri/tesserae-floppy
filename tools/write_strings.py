"""Write the language files from one table, so that every language carries
the same keys (Tesserae insists on that).

    python3 tools/write_strings.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TEXT = {
    # panel
    "title_recent": ("Recently played", "Zuletzt gespielt"),
    "title_shuffle": ("From your library", "Aus deiner Bibliothek"),
    "title_pick_any": ("Pick of the day", "Tipp des Tages"),
    "title_pick_any_hour": ("Pick of the hour", "Tipp der Stunde"),
    "title_pick": ("Album of the day", "Album des Tages"),
    "title_pick_hour": ("Album of the hour", "Album der Stunde"),
    "title_top": ("Most played", "Meistgespielt"),
    "title_top_artists": ("Top artists", "Top-Künstler"),
    "title_top_albums": ("Top albums", "Top-Alben"),
    "just_now": ("Just now", "Gerade eben"),
    "ago_min": ("{n} min ago", "vor {n} Min."),
    "yesterday": ("Yesterday {time}", "Gestern {time}"),
    "plays": ("{n} plays", "{n} Wiedergaben"),
    "plays_one": ("1 play", "1 Wiedergabe"),
    "times": ("{n}×", "{n}×"),
    "stale": ("Outdated: showing the last successful load.", "Veraltet: es wird der letzte gelungene Stand gezeigt."),
    "demo": ("Demo: enter the Floppy address and the API token in the widget settings.", "Demo: Floppy-Adresse und API-Token in den Einstellungen des Widgets eintragen."),
    "err_no_access": (
        "Floppy did not accept the token. Check the address and the API token in the widget settings.",
        "Floppy hat den Token nicht akzeptiert. Adresse und API-Token in den Einstellungen des Widgets prüfen.",
    ),
    "err_not_found": (
        "Floppy has no such page. Check the address in the widget settings.",
        "Diese Seite gibt es in Floppy nicht. Die Adresse in den Einstellungen des Widgets prüfen.",
    ),
    "err_unreachable": ("Floppy can't be reached right now.", "Floppy ist gerade nicht erreichbar."),
    "err_bad_reply": ("Floppy sent an unexpected answer.", "Floppy hat eine unerwartete Antwort gesendet."),
    "err_no_user": (
        "Floppy did not say which user the token belongs to.",
        "Floppy hat nicht gesagt, zu welchem Benutzer der Token gehört.",
    ),
    "err_no_library": ("Nothing in your library matches these filters.", "Nichts in deiner Bibliothek passt auf diese Filter."),
    "err_no_plays": ("Nothing has been played yet.", "Es wurde noch nichts abgespielt."),
    "err_down": ("Floppy is not responding right now. Try again later.", "Floppy antwortet gerade nicht. Später erneut versuchen."),
    "status.planning": ("Planning", "Geplant"),
    "status.in progress": ("In progress", "In Arbeit"),
    "status.completed": ("Completed", "Abgeschlossen"),
    "status.paused": ("Paused", "Pausiert"),
    "status.dropped": ("Dropped", "Abgebrochen"),
    "kind.track": ("Track", "Titel"),
    "kind.tv": ("Series", "Serie"),
    "kind.album": ("Album", "Album"),
    "kind.artist": ("Artist", "Künstler"),
    "kind.movie": ("Film", "Film"),
    "kind.episode": ("Episode", "Episode"),
    "kind.anime": ("Anime", "Anime"),
    "kind.podcast": ("Podcast", "Podcast"),
    "kind.book": ("Book", "Buch"),
    "kind.comic": ("Comic", "Comic"),
    "kind.game": ("Game", "Videospiel"),
    "kind.boardgame": ("Board game", "Brettspiel"),
    # settings
    "settings.base_url.label": ("Floppy address", "Floppy-Adresse"),
    "settings.api_token.label": ("API token", "API-Token"),
    # cell options
    "cell_options.mode.label": ("Show", "Anzeigen"),
    "cell_options.mode.choices.recent.label": ("Recently played", "Zuletzt gespielt"),
    "cell_options.mode.choices.shuffle.label": ("Random picks from the library", "Zufällige Auswahl aus der Bibliothek"),
    "cell_options.mode.choices.pick.label": ("Pick of the day", "Tipp des Tages"),
    "cell_options.mode.choices.top.label": ("Most played", "Meistgespielt"),
    "cell_options.mode.help": (
        "Recently played lists the newest plays of the media chosen below. The library modes draw from the titles you track in Floppy, for the media chosen there. Most played reads Floppy's statistics.",
        "Zuletzt gespielt führt die neuesten Wiedergaben der unten gewählten Medien auf. Die Bibliotheks-Modi wählen aus den in Floppy verfolgten Titeln der dort gewählten Medien. Meistgespielt liest die Statistik von Floppy.",
    ),
    "cell_options.media.label": ("Media", "Medien"),
    "cell_options.media.choices.music.label": ("Music", "Musik"),
    "cell_options.media.choices.movie.label": ("Films", "Filme"),
    "cell_options.media.choices.tv.label": ("Series episodes", "Serienfolgen"),
    "cell_options.media.choices.podcast.label": ("Podcasts", "Podcasts"),
    "cell_options.media.choices.book.label": ("Books", "Bücher"),
    "cell_options.media.choices.comic.label": ("Comics", "Comics"),
    "cell_options.media.choices.game.label": ("Video games", "Videospiele"),
    "cell_options.media.choices.boardgame.label": ("Board games", "Brettspiele"),
    "cell_options.media.choices.anime.label": ("Anime", "Anime"),
    "cell_options.library_media.label": ("Media", "Medien"),
    "cell_options.library_media.choices.music.label": ("Music albums", "Musikalben"),
    "cell_options.library_media.choices.movie.label": ("Films", "Filme"),
    "cell_options.library_media.choices.tv.label": ("Series", "Serien"),
    "cell_options.library_media.choices.podcast.label": ("Podcasts", "Podcasts"),
    "cell_options.library_media.choices.book.label": ("Books", "Bücher"),
    "cell_options.library_media.choices.comic.label": ("Comics", "Comics"),
    "cell_options.library_media.choices.game.label": ("Video games", "Videospiele"),
    "cell_options.library_media.choices.boardgame.label": ("Board games", "Brettspiele"),
    "cell_options.library_media.choices.anime.label": ("Anime", "Anime"),
    "cell_options.library_media.help": (
        "Which media the picks come from. With several, each place is drawn from one of them in turn.",
        "Aus welchen Medien die Auswahl stammt. Bei mehreren wird jeder Platz reihum aus einem davon gezogen.",
    ),
    "cell_options.media.help": (
        "Which kinds of media the list shows. Several episodes of one series in a row become one entry that says how many.",
        "Welche Arten von Medien die Liste zeigt. Mehrere Folgen einer Serie hintereinander werden zu einem Eintrag, der sagt, wie viele es waren.",
    ),
    "cell_options.layout.label": ("Layout", "Layout"),
    "cell_options.layout.choices.auto.label": ("Automatic", "Automatisch"),
    "cell_options.layout.choices.list.label": ("List", "Liste"),
    "cell_options.layout.choices.grid.label": ("Covers", "Cover"),
    "cell_options.layout.choices.feature.label": ("One large, the rest as a list", "Ein großes, die übrigen als Liste"),
    "cell_options.layout.help": (
        "Automatic chooses by cell size: a list for plays and statistics, one large cover with a list beside it for albums.",
        "Automatisch wählt nach Zellengröße: eine Liste für Wiedergaben und Statistik, ein großes Cover mit Liste daneben bei Alben.",
    ),
    "cell_options.count.label": ("How many", "Wie viele"),
    "cell_options.count.help": (
        "How many entries to show. Album of the day always shows one.",
        "Wie viele Einträge gezeigt werden. Album des Tages zeigt immer nur eines.",
    ),
    "cell_options.rotate.label": ("New choice", "Neue Auswahl"),
    "cell_options.rotate.choices.day.label": ("Every day", "Täglich"),
    "cell_options.rotate.choices.hour.label": ("Every hour", "Stündlich"),
    "cell_options.rotate.choices.render.label": ("On every refresh", "Bei jeder Aktualisierung"),
    "cell_options.rotate.help": (
        "How long the same albums stay. An e-ink panel refreshes often; a choice that holds is calmer to read.",
        "Wie lange dieselben Alben bleiben. Ein E-Ink-Display aktualisiert oft; eine Auswahl, die bleibt, ist ruhiger zu lesen.",
    ),
    "cell_options.status.label": ("Status", "Status"),
    "cell_options.status.choices..label": ("Any", "Beliebig"),
    "cell_options.status.choices.Planning.label": ("Planning", "Geplant"),
    "cell_options.status.choices.In progress.label": ("In progress", "In Arbeit"),
    "cell_options.status.choices.Completed.label": ("Completed", "Abgeschlossen"),
    "cell_options.status.choices.Paused.label": ("Paused", "Pausiert"),
    "cell_options.status.choices.Dropped.label": ("Dropped", "Abgebrochen"),
    "cell_options.status.help": (
        "Only titles with this status in Floppy. “Planning” makes the widget a to-listen list.",
        "Nur Titel mit diesem Status in Floppy. „Geplant“ macht das Widget zur Noch-zu-entdecken-Liste.",
    ),
    "cell_options.kinds.label": ("Release type", "Veröffentlichungsart"),
    "cell_options.kinds.choices.any.label": ("Any", "Beliebig"),
    "cell_options.kinds.choices.album.label": ("Albums", "Alben"),
    "cell_options.kinds.choices.single.label": ("Singles", "Singles"),
    "cell_options.kinds.choices.ep.label": ("EPs", "EPs"),
    "cell_options.kinds.help": (
        "Albums keeps every release that Floppy lists as an album, including compilations and live albums.",
        "Alben behält jede Veröffentlichung, die Floppy als Album führt, auch Kompilationen und Live-Alben.",
    ),
    "cell_options.covers_only.label": ("Only titles with a cover", "Nur mit Cover"),
    "cell_options.covers_only.help": (
        "Leaves out titles Floppy has no cover for. Without it they can still appear, but among the titles read, those with a cover are preferred.",
        "Lässt Titel ohne Cover in Floppy weg. Sonst können sie erscheinen, aber unter den gelesenen Titeln werden solche mit Cover bevorzugt.",
    ),
    "cell_options.min_rating.label": ("Rated at least", "Mindestbewertung"),
    "cell_options.min_rating.choices.0.label": ("Any rating", "Jede Bewertung"),
    "cell_options.min_rating.help": (
        "Only titles you scored this high or higher in Floppy. Unrated titles are left out.",
        "Nur Titel, die du in Floppy mindestens so hoch bewertet hast. Unbewertete entfallen.",
    ),
    "cell_options.top_what.label": ("Ranking", "Rangliste"),
    "cell_options.top_what.choices.artists.label": ("Artists", "Künstler"),
    "cell_options.top_what.choices.albums.label": ("Albums", "Alben"),
    "cell_options.range.label": ("Period", "Zeitraum"),
    "cell_options.range.choices.week.label": ("This week", "Diese Woche"),
    "cell_options.range.choices.month.label": ("This month", "Dieser Monat"),
    "cell_options.range.choices.year.label": ("This year", "Dieses Jahr"),
    "cell_options.range.choices.all.label": ("All time", "Gesamt"),
    "cell_options.top_what.help": (
        "Artists or albums, by the plays Floppy has recorded.",
        "Künstler oder Alben, nach den Wiedergaben, die Floppy erfasst hat.",
    ),
    "cell_options.range.help": (
        "Which period the ranking covers. “All time” takes Floppy a while with a long history; the result is kept for an hour.",
        "Welchen Zeitraum die Rangliste abdeckt. „Insgesamt“ dauert bei langer Historik etwas; das Ergebnis wird eine Stunde behalten.",
    ),
    "cell_options.title.label": ("Title", "Titel"),
    "cell_options.title.placeholder": ("Recently played", "Zuletzt gespielt"),
    "cell_options.title.help": ("Replaces the title at the top of the widget.", "Ersetzt den Titel oben im Widget."),
}

# A choice's label is the same word in both languages unless the table
# above says otherwise; the number choices are just the number.
AUTO = {
    "cell_options.min_rating.choices.6.label": ("6", "6"),
    "cell_options.min_rating.choices.7.label": ("7", "7"),
    "cell_options.min_rating.choices.8.label": ("8", "8"),
    "cell_options.min_rating.choices.9.label": ("9", "9"),
    "settings.base_url.placeholder": ("http://floppy.local:8001", "http://floppy.local:8001"),
    "settings.api_token.placeholder": (
        "Settings → Access & Tokens → API Token in Floppy",
        "Einstellungen → Zugriff & Tokens → API-Token in Floppy",
    ),
}


def main() -> None:
    table = {**TEXT, **AUTO}
    for index, language in enumerate(("en", "de")):
        path = ROOT / "strings" / f"{language}.json"
        path.write_text(
            json.dumps({key: text[index] for key, text in table.items()}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"{path.relative_to(ROOT)}: {len(table)} keys")


if __name__ == "__main__":
    main()
