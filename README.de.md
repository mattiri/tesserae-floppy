# Floppy, Media — ein Widget für Tesserae

Zeigt auf einem E-Ink-Panel, was in [Floppy](https://github.com/dannyvfilms/Floppy) zuletzt gespielt wurde, oder wählt daraus Titel aus: als Erinnerung und als Vorschlag, was sich als Nächstes lohnt.

Vier Ansichten, in jeder Zelle einzeln einstellbar:

| Anzeigen | Inhalt |
|---|---|
| **Zuletzt gespielt** | die neuesten Einträge aus dem Verlauf, für die gewählten Medien (Musik, Filme, Serienfolgen, Podcasts, Bücher, Comics, Videospiele, Brettspiele, Anime) |
| **Zufällige Auswahl aus der Bibliothek** | Titel aus den in Floppy verfolgten Einträgen: Musikalben (je Interpret höchstens eines), Filme, Serien, Podcasts, Bücher, Comics, Video- und Brettspiele, Anime |
| **Tipp des Tages** | ein einziger Titel, groß, mit Cover, Jahr, Status und Genres; bei nur Musik heißt es „Album des Tages“ |
| **Meistgespielt** | die Statistik von Floppy: die meistgespielten Künstler oder Alben in Woche, Monat, Jahr oder insgesamt |

Dazu kommen Layout (Liste, Cover-Wand, ein großes Cover mit Liste daneben) und weitere Optionen; die Liste steht unten.

## Bilder

Von Tesserae gezeichnet, mit den erfundenen Titeln aus den Prüfungen des Widgets.

| Zuletzt gespielt | Aus deiner Bibliothek, ein großes mit Liste |
|---|---|
| ![Zuletzt gespielt: eine Liste von fünf Einträgen mit Cover, Interpret und Uhrzeit](docs/screenshots/lg.png) | ![Aus deiner Bibliothek: ein großes Cover mit einem Buch, darunter eine Liste](docs/screenshots/extra-1.png) |

| Aus deiner Bibliothek, Cover | Tipp des Tages | Meistgespielt |
|---|---|---|
| ![Aus deiner Bibliothek: sechs Cover in zwei Reihen, jeweils mit Titel und Interpret](docs/screenshots/extra-2.png) | ![Tipp des Tages: ein Film mit Cover, Genres und Jahr](docs/screenshots/extra-3.png) | ![Top-Künstler: zwei Künstler mit Balken für die Zahl ihrer Wiedergaben](docs/screenshots/extra-4.png) |

## Einrichten

1. Widget installieren: in Tesserae unter **Widgets → Browse catalog** nach „Floppy, Media“ suchen und **Install** wählen. Solange es dort nicht gelistet ist, die Datei `floppy_media.zip` unter **Widgets → Upload widget** hochladen (sie baut `python3 tools/build_zip.py`).
2. In Tesserae unter **Einstellungen → Plugins → Floppy, Media** die Floppy-Adresse (zum Beispiel `http://floppy.local:8001`) und den API-Token eintragen. Den Token gibt es in Floppy unter **Settings → Access & Tokens → API Token**.
3. Das Widget in ein Dashboard legen und die Zelle einstellen.

Solange Adresse und Token fehlen, zeigt das Widget erfundene Beispiele.

Das Widget liest nur. Es ändert nichts in Floppy und braucht dafür denselben Token, den auch die anderen Schnittstellen nutzen.

## Optionen der Zelle

| Option | Gilt für | Bedeutung |
|---|---|---|
| **Anzeigen** | alle | welche der vier Ansichten |
| **Medien** | Zuletzt gespielt | welche Arten von Medien die Liste führt. Voreingestellt: Musik, Filme, Serienfolgen, Podcasts |
| **Layout** | alle | Liste, Cover, ein großes mit Liste darunter oder automatisch nach Zellengröße |
| **Wie viele** | alle | Zahl der Einträge; Album des Tages zeigt immer eines |
| **Neue Auswahl** | Bibliothek | täglich, stündlich oder bei jeder Aktualisierung. Voreingestellt täglich, damit das Panel nicht bei jedem Auffrischen andere Alben zeigt |
| **Medien** (unter der Auswahl) | Bibliothek | aus welchen Medien die Auswahl stammt; bei mehreren wird jeder Platz reihum aus einem davon gezogen. Voreingestellt: Musikalben, Filme, Serien, Bücher, Podcasts |
| **Status** | Bibliothek | nur Titel mit diesem Status in Floppy (bei Podcasts ohne Wirkung, sie haben keinen). „Geplant“ macht das Widget zur Hören-will-Liste |
| **Veröffentlichungsart** | Bibliothek | bei Musikalben: Alben, Singles oder EPs |
| **Nur mit Cover** | Bibliothek | lässt Titel ohne Cover weg. Ohne die Option können sie erscheinen; unter den gelesenen Titeln werden solche mit Cover bevorzugt (bei Podcasts nicht, die meisten haben keins) |
| **Mindestbewertung** (unter Weitere Optionen) | Bibliothek | nur Titel mit dieser Bewertung oder höher |
| **Rangliste**, **Zeitraum** | Meistgespielt | Künstler oder Alben; Woche, Monat, Jahr oder insgesamt |
| **Titel** (unter Weitere Optionen) | alle | ersetzt die Überschrift |

## Was zu wissen ist

- **Die Auswahl bleibt liegen.** Bei „täglich“ hängt die Ziehung vom Datum ab; zwei Zellen mit gleichen Einstellungen wählen trotzdem verschiedene Alben, und mit „stündlich“ kommt jede Stunde ein neues.
- **Bibliothek heißt: verfolgte Einträge.** Bei Musik legt Floppy für jedes Album eines Interpreten einen Eintrag an, sobald die Diskografie geladen ist. Deshalb stehen dort oft weit mehr Alben, als man selbst gepflegt hat; der Status und die Bewertung grenzen das ein. Ein Medium mit einer kleinen Bibliothek (z. B. zwölf Büchern) gibt übrig bleibende Plätze an die anderen ab.
- **Podcasts** werden als Sendungen gezogen, nicht als einzelne Folgen.
- **Cover** lädt der Tesserae-Server, wandelt sie in kleine graue Bilder um und behält sie im Datenordner des Widgets. Das Panel fragt dafür weder Floppy noch eine Cover-Seite ab.
- **Insgesamt** in „Meistgespielt“ dauert bei langer Hörhistorik das erste Mal länger bei einer Hörhistorik mit zigtausend Wiedergaben etwa 20 Sekunden). Das Widget behält das Ergebnis eine Stunde; die Zeiträume „Jahr“ und „Monat“ antworten in unter einer Sekunde. Bis die Auswertung da ist, zeigt die Zelle beim ersten Aufbau eventuell eine Zeitüberschreitung, beim nächsten Aufbau das Ergebnis.
- **Tipp des Tages** ändert sich um Mitternacht Ortszeit des Tesserae-Servers.
- Ist Floppy nicht erreichbar, zeigt das Widget den letzten geladenen Stand und kennzeichnet ihn als veraltet.
- Geprüft wurde gegen Floppy v26.12 (Dezember 2026) mit den Schnittstellen `/api/v1/history/`, `/api/v1/music/albums/`, `/api/v1/media/<typ>/`, `/api/v1/podcasts/shows/` und den Statistik-Routen unter `/apis/listenbrainz/1/stats/user/…`. Ändert Floppy seine Antworten, passt das Widget mit einer neuen Fassung.

## Entwickeln

- `python3 tests/test_server.py` prüft den Server gegen einen nachgebauten Floppy, ohne Netz.
- `python3 tools/preview.py --options '{"mode": "pick"}' --locale de` zeichnet das Widget in Chrome: mit den Beispieldaten des Manifests (`--sample`, Standard), mit der Demo (`--demo`) oder mit einem echten Floppy (Adresse und Token als JSON in der Umgebungsvariable `FLOPPY_SETTINGS`, damit der Token nicht in der Prozessliste steht). Cover brauchen Pillow, das Tesserae mitbringt; das Skript nimmt dafür am besten den Interpreter eines Tesserae-Checkouts.
- `python3 tools/build_zip.py` baut `floppy_media.zip`.

## Lizenz

AGPL-3.0-or-later, siehe `LICENSE`.
