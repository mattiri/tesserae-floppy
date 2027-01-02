"""floppy_media/server.py against a stand-in for Floppy.

No network: the module's ``_get`` and ``_fetch_image`` are replaced by
functions that answer the requests the widget makes, from a small
library and history written around a fixed clock. Every name in it is
invented.

Run with ``python3 tests/test_server.py`` or ``pytest tests/test_server.py``.
"""

from __future__ import annotations

import importlib.util
import io
import json
import random
import re
import sys
import tempfile
from datetime import date, datetime, time as dtime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

_SERVER = Path(__file__).resolve().parents[1] / "server.py"

SETTINGS = {"base_url": "http://floppy.example:8001/", "api_token": "secret-token"}
ONE = timezone(timedelta(hours=1))

# Artists, each with a run of album ids, as Floppy assigns them.
ARTISTS = ["Aurora Lane", "Bruno Mole", "Cassis", "Dorian Fell", "Ella Nocturne",
           "Fjord", "Greta Kessel", "Harbour Lights", "Ivy Milton", "Jonas Reed"]
STATUS = {"Planning": "Planning", "In progress": "In progress", "Completed": "Completed"}
ALBUM_TITLES = [
    "The Long Way Home", "Paper Boats", "Undertow", "Field Notes", "Late Set", "Parallel",
    "Northlight", "Slow Radio", "Tidal", "Winter Songs", "Arcade", "Half Past",
    "Small Hours", "Glasshouse", "Ferry Crossing", "Night Bus", "Salt Marsh", "Turnstile",
    "Lanterns", " Harbour Lights", "Off Season", "Blue Hour", "Copper", "Still Water", "Homebound",
]
ALBUMS: list[dict[str, Any]] = []
for _artist_index, _artist in enumerate(ARTISTS):
    for _n in range(25):
        _id = _artist_index * 25 + _n + 1
        _status = ("In progress", "Planning", "Completed")[_n % 3]
        ALBUMS.append({
            "id": _id,
            "title": ALBUM_TITLES[_n].strip(),
            "artist_id": _artist_index + 1,
            "artist_name": _artist,
            "release_date": f"{2000 + _n % 20}-03-0{1 + _n % 9}",
            "release_type": ("Album", "Single", "EP", "Album + Compilation")[_n % 4],
            "image": "" if _n % 5 == 0 else f"https://covers.example/{_id}.jpg",
            "genres": ["Indie", "Rock", "...4 more"],
            "tracker": {"status": _status, "score": 9.0 if _n == 7 else None},
        })


# Tracked titles of the other media, in the shape of /api/v1/media/<type>/.
TITLE_NAMES = [
    "The Long Way Home", "A River in Winter", "Night Bus to Somewhere", "The Cartographer's Daughter",
    "Field Notes", "Half Past Never", "The Glasshouse", "Letters from the Coast", "Small Hours",
    "The Lighthouse Keeper", "Turnstile", "Salt Marsh", "Off Season", "Blue Hour", "Copper",
    "Still Water", "Paper Boats", "Harbour", "Winter Songs", "The Quiet Year", "Undertow",
    "Lanterns", "Ferry Crossing", "Northlight", "Homebound", "Arcade", "Slow Radio", "Tidal",
    "Late Set", "Parallel",
]


def _row(kind: str, n: int) -> dict[str, Any]:
    status = ("Planning", "In progress", "Completed")[n % 3]
    return {
        # Floppy's status codes: 0 Planning, 1 In progress, 3 Completed
        # (2 is Paused, 4 Dropped).
        "id": 1000 + n, "status": (0, 1, 3)[n % 3], "score": 9.0 if n == 4 else None,
        "item": {"title": TITLE_NAMES[n % len(TITLE_NAMES)], "release_datetime": f"20{10 + n % 20}-05-01T00:00:00Z",
                 "image": "" if n % 4 == 0 else f"https://covers.example/{kind}-{n}.jpg",
                 "genres": ["Drama", "Comedy"], "authors": ["Some Author"] if kind == "book" else []},
        "next_episode": {"episode_code": f"S01E0{n}"} if kind == "tv" else None,
    }


TITLES = {
    "movie": [_row("movie", n) for n in range(30)],
    "tv": [_row("tv", n) for n in range(20)],
    "book": [_row("book", n) for n in range(12)],
    "comic": [], "game": [], "boardgame": [], "anime": [],
}
SHOW_NAMES = ["Slow Radio", "The Long Read", "Night Bus", "Field Notes", "Small Hours",
             "The Quiet Year", "Harbour Lights", "Paper Boats"]
PODCASTS = [{"id": 500 + n, "title": SHOW_NAMES[n], "author": "Someone", "image": ""} for n in range(8)]


def load() -> Any:
    spec = importlib.util.spec_from_file_location("floppy_media_under_test", _SERVER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def history() -> dict[str, Any]:
    """Two days: a track twice, three episodes of one show, a film, a podcast
    heard in two sittings, and a book."""
    # The days are today and yesterday, so the widget's "yesterday" and
    # weekday are the real ones wherever and whenever this runs.
    today_iso = date.today().isoformat()
    yesterday_iso = (date.today() - timedelta(days=1)).isoformat()

    def track(title: str, artist: str, album_id: int, hour: int, plays: int = 1) -> dict[str, Any]:
        album = ALBUMS[album_id - 1]
        return {"media_type": "music", "title": title, "display_title": title,
                "artist_name": artist, "album": {"id": album_id, "title": album["title"],
                                                 "image": album["image"], "artist_name": artist},
                "poster": album["image"], "played_at_local": f"{today_iso}T{hour:02d}:10:00+01:00",
                "play_count": plays, "status": None, "genres": None, "episode_label": None,
                "show": None, "item": {"id": 1}}

    def episode(n: int, hour: int) -> dict[str, Any]:
        return {"media_type": "episode", "title": f"Episode {n}", "display_title": f"Episode {n}",
                "episode_label": f"S01E0{n}", "show": {"id": 50, "title": "Example Valley",
                                                        "image": "https://covers.example/show.jpg"},
                "poster": "https://covers.example/show.jpg",
                "played_at_local": f"{yesterday_iso}T{hour:02d}:00:00+01:00", "play_count": 1,
                "status": "Completed", "genres": ["Comedy"], "artist_name": None, "album": None}

    def other(kind: str, title: str, hour: int) -> dict[str, Any]:
        return {"media_type": kind, "title": title, "display_title": title, "poster": "",
                "played_at_local": f"{yesterday_iso}T{hour:02d}:30:00+01:00", "play_count": 1,
                "status": "In progress" if kind == "book" else "Completed",
                "genres": ["Drama"] if kind == "movie" else None, "episode_label": None,
                "artist_name": None, "album": None,
                "show": {"id": 60, "title": "Slow Radio", "image": ""} if kind == "podcast" else None}

    today = [
        track("Harbour", "Aurora Lane", 2, 9, 1),
        track("Harbour", "Aurora Lane", 2, 8, 1),
        other("podcast", "Paper Boats, episode 12", 7),
        track("Undertow", "Aurora Lane", 3, 6),
    ]
    yesterday = [
        other("podcast", "Paper Boats, episode 12", 22),
        episode(3, 21), episode(2, 20), episode(1, 19),
        other("movie", "The Long Way Home", 18),
        other("book", "Field Notes", 10),
        other("game", "Star Drifter", 9),
    ]
    empty: list[dict[str, Any]] = []
    return {"pagination": {"total": 60}, "results":
            [{"date": today_iso, "entries": today}, {"date": yesterday_iso, "entries": yesterday}]
            + [{"date": f"2026-12-{25 - n:02d}", "entries": empty} for n in range(58)]}


def answer(path: str) -> Any:
    """What the stand-in answers for a request path, or None for a miss."""
    parts = urlsplit(path)
    query = {key: values[-1] for key, values in parse_qs(parts.query).items()}
    if parts.path == "/api/v1/history/":
        # Floppy's word for episodes is "tv"; an entry says "episode".
        wanted = [{"tv": "episode"}.get(w, w) for w in (query.get("types") or "").split(",")]
        data = history()
        for day in data["results"]:
            day["entries"] = [e for e in day["entries"] if e["media_type"] in wanted]
        return data
    if parts.path == "/api/v1/music/albums/":
        rows = ALBUMS
        if query.get("status"):
            rows = [a for a in rows if a["tracker"]["status"] == query["status"]]
        if query.get("rating_min"):
            rows = [a for a in rows if (a["tracker"]["score"] or 0) >= float(query["rating_min"])]
        limit, offset = int(query.get("limit", 20)), int(query.get("offset", 0))
        return {"pagination": {"total": len(rows)}, "results": rows[offset:offset + limit]}
    if parts.path == "/api/v1/podcasts/shows/":
        limit, offset = int(query.get("limit", 20)), int(query.get("offset", 0))
        return {"pagination": {"total": len(PODCASTS)}, "results": PODCASTS[offset:offset + limit]}
    match = re.fullmatch(r"/api/v1/media/([a-z]+)/", parts.path)
    if match:
        rows = list(TITLES.get(match.group(1), []))
        if query.get("status"):
            code = {label: code for code, label in STANDIN.STATUS_BY_CODE.items()}[query["status"]]
            rows = [r for r in rows if r["status"] == code]
        limit, offset = int(query.get("limit", 20)), int(query.get("offset", 0))
        return {"pagination": {"total": len(rows)}, "results": rows[offset:offset + limit]}
    if parts.path == "/apis/listenbrainz/1/validate-token/":
        return {"valid": True, "user_name": "someone"}
    if parts.path == "/apis/listenbrainz/1/stats/user/someone/artists/":
        return {"payload": {"artists": [{"artist_name": "Aurora Lane", "listen_count": 40},
                                        {"artist_name": "Fjord", "listen_count": 12}],
                           "total_artist_count": 2}}
    if parts.path == "/apis/listenbrainz/1/stats/user/someone/release-groups/":
        return {"payload": {"release_groups": [
            {"artist_name": "Aurora Lane", "release_group_name": "The Long Way Home", "listen_count": 9},
            {"artist_name": "Fjord", "release_group_name": "Paper Boats", "listen_count": 3}]}}
    return None


try:
    import PIL  # noqa: F401

    HAS_PIL = True
except ImportError:
    HAS_PIL = False


def png() -> bytes:
    if not HAS_PIL:
        return b""
    from PIL import Image
    out = io.BytesIO()
    Image.new("RGB", (64, 48), (200, 30, 30)).save(out, format="PNG")
    return out.getvalue()


class Floppy:
    """The stand-in, with a switch that makes it fail."""

    def __init__(self) -> None:
        self.down = False
        self.requests: list[str] = []

    def get(self, base: str, path: str, token: str, auth: str, timeout: float = 0) -> Any:
        assert token == "secret-token", "the token from the settings"
        self.requests.append(path)
        if self.down:
            raise STANDIN.UpstreamError("UNREACHABLE")
        payload = answer(path)
        if payload is None:
            raise STANDIN.UpstreamError("NOT_FOUND")
        return payload


STANDIN = load()


def fetch(options: dict[str, Any], ctx: dict[str, Any] | None = None, **_: Any) -> dict[str, Any]:
    return STANDIN.fetch(options, SETTINGS, ctx=ctx or {"data_dir": DATA_DIR, "fresh": True})


def run() -> None:
    global DATA_DIR
    DATA_DIR = Path(tempfile.mkdtemp(prefix="floppy-media-test-"))
    floppy = Floppy()
    STANDIN._get = floppy.get
    STANDIN._fetch_image = lambda url: png() if url.endswith(".jpg") else None
    checks = 0

    def check(condition: bool, what: str) -> None:
        nonlocal checks
        checks += 1
        assert condition, what

    # --- recent -----------------------------------------------------------
    data = fetch({"mode": "recent", "count": 6, "media": ["music", "movie", "tv", "podcast"]})
    check("error" not in data, f"recent: {data.get('error')}")
    kinds = [item["kind"] for item in data["items"]]
    # Newest first; a track twice is one row, three episodes one row, the
    # podcast episode heard on both days one row.
    check(kinds == ["track", "podcast", "track", "episode", "movie"], f"recent order: {kinds}")
    check(data["items"][0]["plays"] == 2, "the track heard twice counts two")
    if HAS_PIL:
        check(str(data["items"][0]["cover"]).startswith("data:image/jpeg;base64,"), "its cover is inlined")
    else:
        print("note: no Pillow here, covers are not checked (Tesserae brings its own)")
    check(data["items"][1]["plays"] == 2 and data["items"][1]["artist"] == "Slow Radio", "podcast sittings fold")
    check(data["items"][3]["label"] == "S01E03" and data["items"][3]["plays"] == 3, "episodes of a show fold")
    check(data["items"][3]["title"] == "Episode 3", "the newest episode is the one named")
    check(data["items"][4]["cover"] is None, "a film without a picture has no cover")
    check(data["items"][0]["ts"] == int(datetime.combine(date.today(), dtime(9, 10), tzinfo=ONE).timestamp()),
          "time in the entry's own offset")

    # Only music was asked for: films and the rest stay out.
    data = fetch({"mode": "recent", "count": 5, "media": ["music"]})
    check([i["kind"] for i in data["items"]] == ["track", "track"], "media filter: music only")
    check("types=music" in floppy.requests[-1], "the filter goes to Floppy")
    books = fetch({"mode": "recent", "count": 5, "media": ["book", "game"]})
    check([i["kind"] for i in books["items"]] == ["book", "game"] and books["items"][0]["status"] == "In progress",
          "books and games, with a book's status")
    data = fetch({"mode": "recent", "count": 5, "media": ["boardgame"]})
    check(data.get("error") == STANDIN.MSG["NO_PLAYS"], "nothing of a kind: a message, not an empty list")
    # A media list that isn't one falls back to the default.
    data = fetch({"mode": "recent", "count": 5, "media": "nonsense"})
    check(len(data["items"]) == 5, "an unknown media list uses the default")
    data = fetch({"mode": "recent", "count": 5, "media": ["movie", "tv"]})
    check([i["kind"] for i in data["items"]] == ["episode", "movie"], "series and films only")

    # --- shuffle and pick -------------------------------------------------
    options = {"mode": "shuffle", "count": 5, "rotate": "day", "library_media": ["music"]}
    first = fetch(options, {"data_dir": DATA_DIR, "placement_id": "a"})
    check("error" not in first and len(first["items"]) == 5, f"shuffle: {first.get('error')}")
    artists = [item["artist"] for item in first["items"]]
    check(len(set(artists)) == 5, f"no two albums by one artist: {artists}")
    again = fetch(options, {"data_dir": DATA_DIR, "placement_id": "a"})
    check([i["id"] for i in again["items"]] == [i["id"] for i in first["items"]], "the same day, the same albums")
    elsewhere = fetch(options, {"data_dir": DATA_DIR, "placement_id": "b"})
    check([i["id"] for i in elsewhere["items"]] != [i["id"] for i in first["items"]], "another cell, other albums")
    hourly = fetch({**options, "rotate": "hour"}, {"data_dir": DATA_DIR, "placement_id": "a"})
    check([i["id"] for i in hourly["items"]] != [i["id"] for i in first["items"]], "another rhythm, other albums")
    # Every request Floppy saw for the library was a small page at some offset.
    pages = [p for p in floppy.requests if p.startswith("/api/v1/music/albums/")]
    check(all("limit=60" in p or "limit=1" in p for p in pages), "library pages stay small")

    planning = fetch({**options, "status": "Planning"})
    check({i["status"] for i in planning["items"]} == {"Planning"}, "status filter")
    check(any("status=Planning" in p for p in floppy.requests), "status goes to Floppy")
    eps = fetch({**options, "kinds": "ep"})
    check({i["release_type"] for i in eps["items"]} == {"EP"}, "release type filter")
    rated = fetch({**options, "min_rating": 9})
    check(all(i["score"] == 9.0 for i in rated["items"]), "rating filter")
    covers = fetch({**options, "covers_only": True})
    check(all(i["cover"] for i in covers["items"]) if HAS_PIL else len(covers["items"]) == 5, "only albums with a cover")
    none = fetch({**options, "status": "Dropped"})
    check(none.get("error") == STANDIN.MSG["NO_LIBRARY"], "nothing matches: a message")

    pick = fetch({"mode": "pick", "count": 5, "rotate": "day", "library_media": ["music"]}, {"data_dir": DATA_DIR, "placement_id": "a"})
    check(len(pick["items"]) == 1 and pick["items"][0]["kind"] == "album", "pick shows one album")

    # --- the other media ------------------------------------------------
    mixed = fetch({"mode": "shuffle", "count": 6, "rotate": "day", "library_media": ["music", "movie", "tv", "book"]},
                  {"data_dir": DATA_DIR, "placement_id": "c"})
    check("error" not in mixed and len(mixed["items"]) == 6, f"mixed library: {mixed.get('error')}")
    kinds = sorted({i["kind"] for i in mixed["items"]})
    check(kinds == ["album", "book", "movie", "tv"], f"every chosen medium is drawn from: {kinds}")
    check(all(len({i["id"] for i in mixed["items"] if i["kind"] == k}) == len([i for i in mixed["items"] if i["kind"] == k])
              for k in kinds), "no title twice")
    show = next(i for i in mixed["items"] if i["kind"] == "tv")
    check(show["label"].startswith("S01E") and show["year"] == 2010 + (show["id"] - 1000) % 20, "a series: next episode and year")
    book = next(i for i in mixed["items"] if i["kind"] == "book")
    check(book["artist"] == "Some Author", "a book: its author")
    film = next(i for i in mixed["items"] if i["kind"] == "movie")
    check(film["status"] in ("Planning", "In progress", "Completed") and film["genres"] == ["Drama", "Comedy"], "a film: status and genres")
    # A small library hands its places on: twelve books can't fill six
    # places next to nothing else, and one medium alone with nothing at all
    # doesn't leave the cell empty.
    podcasts = fetch({"mode": "shuffle", "count": 4, "library_media": ["podcast"]})
    check(len(podcasts["items"]) == 4 and {i["kind"] for i in podcasts["items"]} == {"podcast"}, "podcasts come from their shows")
    books = fetch({"mode": "shuffle", "count": 20, "library_media": ["book"]})
    check(len(books["items"]) == 12, f"twelve books at most: {len(books['items'])}")
    fallback = fetch({"mode": "shuffle", "count": 3, "library_media": ["game", "movie"]})
    check(len(fallback["items"]) == 3 and {i["kind"] for i in fallback["items"]} == {"movie"}, "an empty medium steps aside")
    # The draw depends on the day, so the same cells are checked on other
    # days too: a medium with enough titles fills the places every day,
    # even when a later try lands on titles that were already chosen.
    real_period = STANDIN._period
    short: list[tuple[str, list[str], int]] = []
    try:
        for day in range(40):
            that_day = (date.today() + timedelta(days=day)).isoformat()
            STANDIN._period = lambda rotate, that_day=that_day: that_day if rotate == "day" else real_period(rotate)
            for media, count in ((["game", "movie"], 3), (["game", "movie", "comic"], 6),
                                 (["movie", "tv", "book", "music"], 6), (["book", "tv"], 5)):
                drawn = fetch({"mode": "shuffle", "count": count, "library_media": media})
                if len(drawn["items"]) != count:
                    short.append((that_day, media, len(drawn["items"])))
    finally:
        STANDIN._period = real_period
    check(not short, f"every day fills the places: {short[:3]}")
    nothing = fetch({"mode": "shuffle", "count": 3, "library_media": ["game"]})
    check(nothing.get("error") == STANDIN.MSG["NO_LIBRARY"], "nothing tracked of a medium: a message")
    planned = fetch({"mode": "pick", "library_media": ["movie"], "status": "Planning"})
    check(len(planned["items"]) == 1 and planned["items"][0]["status"] == "Planning", "a film on the planning list")
    unknown = fetch({"mode": "shuffle", "count": 3, "library_media": "nonsense"})
    check(len(unknown["items"]) == 3, "an unknown media list uses the default")

    # --- top --------------------------------------------------------------
    data = fetch({"mode": "top", "top_what": "artists", "range": "year", "count": 5})
    check([i["title"] for i in data["items"]] == ["Aurora Lane", "Fjord"], "top artists")
    check(data["items"][0]["plays"] == 40 and data["items"][0]["rank"] == 1, "plays and rank")
    check("/stats/user/someone/artists/?count=5&range=this_year" in floppy.requests[-1], "statistics route")
    data = fetch({"mode": "top", "top_what": "albums", "range": "all", "count": 5})
    check([i["title"] for i in data["items"]] == ["The Long Way Home", "Paper Boats"], "top albums")
    check(data["items"][0]["artist"] == "Aurora Lane", "an album's artist")

    # --- demo, failure, stale ----------------------------------------------
    demo = STANDIN.fetch({"mode": "recent", "count": 4}, {"base_url": "", "api_token": ""}, ctx={"data_dir": DATA_DIR})
    check(demo["demo"] is True and len(demo["items"]) == 4, "demo without a Floppy")
    demo = STANDIN.fetch({"mode": "pick", "count": 4}, {}, ctx={"data_dir": DATA_DIR})
    check(demo["demo"] and len(demo["items"]) == 1, "demo of a pick is one album")

    # A Floppy that is down: the last answer still shows, marked outdated.
    good = {"data_dir": DATA_DIR, "fresh": False}
    check("error" not in fetch({"mode": "recent", "count": 3, "media": ["music"]}, good), "warm the cache")
    # ... and let it grow older than the widget reuses it.
    import os
    import time
    old = time.time() - STANDIN.RECENT_TTL_S - 10
    for cached in DATA_DIR.glob("api_*.json"):
        os.utime(cached, (old, old))
    floppy.down = True
    stale = fetch({"mode": "recent", "count": 3, "media": ["music"]}, good)
    check(stale.get("stale") is True and len(stale["items"]) == 2, "stale answer while Floppy is down")
    check(fetch({"mode": "top", "count": 3}, {"data_dir": tempfile.mkdtemp(), "fresh": False}).get("error")
          == STANDIN.MSG["UNREACHABLE"], "nothing cached: the message")
    floppy.down = False
    fresh = fetch({"mode": "recent", "count": 3, "media": ["music"]}, good)
    check(fresh.get("stale") is False and len(fresh["items"]) == 2, "Floppy back: a fresh answer")
    # A token Floppy refuses is said in so many words.
    refused = Floppy()
    refused.get = lambda *_, **__: (_ for _ in ()).throw(STANDIN.UpstreamError("NO_ACCESS"))
    STANDIN._get = refused.get
    check(fetch({"mode": "recent", "count": 3}).get("error") == STANDIN.MSG["NO_ACCESS"], "a refused token")
    STANDIN._get = floppy.get

    # --- nothing up the sleeve ----------------------------------------------
    src = _SERVER.read_text(encoding="utf-8")
    check("192.168." not in src, "no private address in server.py")

    print(f"ok: {checks} checks")


if __name__ == "__main__":
    run()
