"""floppy_media: recently played and suggestions from your Floppy.

Floppy (https://github.com/dannyvfilms/Floppy) is a self-hosted media
tracker for music, podcasts, films and series. This widget only reads
from it, never writes. Its first version covers music:

``recent``    the newest plays, from ``/api/v1/history/`` (tracks, with the
              album they belong to and its cover);
``shuffle``   random albums from the tracked library, from
              ``/api/v1/music/albums/``; one album per artist, so a page
              doesn't turn into five records by the same band;
``pick``      one album from the library, large ("album of the day");
``top``       the most played artists or albums, from Floppy's
              ListenBrainz-shaped statistics routes.

Which albums count as "the library" is narrowed by the cell's status,
rating and release-type options; Floppy filters by status and rating
itself. The random picks are seeded by the hour or the day, so a panel
that refreshes every few minutes doesn't get a new answer each time.

Covers are fetched here, on the server, turned into small grey JPEGs,
cached in ``data_dir`` and inlined as data URIs: the panel never talks
to Floppy or to a cover host, and the token never leaves the server.
Without a configured Floppy, ``fetch()`` returns a demo payload.
"""

from __future__ import annotations

import base64
import concurrent.futures
import contextvars
import hashlib
import io
import json
import math
import random
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

USER_AGENT = "tesserae/0.1 (+floppy_media)"
HTTP_TIMEOUT_S = 8
COVER_TIMEOUT_S = 8
COVER_MAX_BYTES = 12 * 1024 * 1024

# How long an answer from Floppy is reused. Plays arrive every few
# minutes; the library and the statistics hardly move.
RECENT_TTL_S = 60
LIBRARY_TTL_S = 10 * 60
# All-time statistics take Floppy a while with a long history, so
# they are kept longer once they are in.
STATS_TIMEOUT_S = 45
TOP_TTL_S = 60 * 60
USER_TTL_S = 24 * 3600
COVER_TTL_S = 30 * 24 * 3600
COVER_MISS_TTL_S = 12 * 3600
# When Floppy is down, an answer this old still beats an error.
STALE_OK_S = 6 * 3600

MAX_ITEMS = 16
PAGE_SIZE = 60
MAX_PAGES = 6
# Side of the cover, in pixels. Grey JPEG, read from a metre away.
COVER_PX = 200
COVER_PX_LARGE = 360

MODES = ("recent", "shuffle", "pick", "top")
# Floppy's tracker statuses, as its API spells them.
STATUSES = ("Planning", "In progress", "Completed", "Paused", "Dropped")
# What a release type has to contain for the cell's ``kinds`` option.
KINDS = {"album": "Album", "single": "Single", "ep": "EP"}
RANGES = {"week": "this_week", "month": "month", "year": "this_year", "all": "all_time"}
ROTATES = ("render", "hour", "day")
# The media the history can be asked for, by the word Floppy's ``types``
# filter uses, and the kind an entry gets here. "tv" is how Floppy spells
# episodes; an entry then says "episode".
MEDIA = {
    "music": "track",
    "movie": "movie",
    "tv": "episode",
    "podcast": "podcast",
    "book": "book",
    "comic": "comic",
    "game": "game",
    "boardgame": "boardgame",
    "anime": "anime",
    # what an entry itself says, for reading one back
    "episode": "episode",
}
DEFAULT_MEDIA = ("music", "movie", "tv", "podcast")
DEFAULT_LIBRARY_MEDIA = ("music", "movie", "tv", "book", "podcast")

# Fixed English sentences. client.js knows them by their wording, so they
# double as stable ids and are not reworded casually.
MSG = {
    "NO_ACCESS": "Floppy did not accept the token. Check the address and the API token in the widget settings.",
    "NOT_FOUND": "Floppy has no such page. Check the address in the widget settings.",
    "UNREACHABLE": "Floppy can't be reached right now.",
    "BAD_REPLY": "Floppy sent an unexpected answer.",
    "NO_USER": "Floppy did not say which user the token belongs to.",
    "NO_LIBRARY": "Nothing in your library matches these filters.",
    "NO_PLAYS": "Nothing has been played yet.",
}
for _code in (500, 502, 503, 504):
    MSG[f"HTTP_{_code}"] = "Floppy is not responding right now. Try again later."


class UpstreamError(Exception):
    """A failure the cell can explain. ``str(err)`` is a key in MSG."""


def _int(value: Any, default: int, lo: int, hi: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(lo, min(hi, number))


def _choice(value: Any, allowed: tuple[str, ...], default: str) -> str:
    text = str(value or "").strip().lower()
    return text if text in allowed else default


def _text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _norm(value: Any) -> str:
    """For comparing titles: lower case, no accents, letters and digits."""
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


# ---------------------------------------------------------------------------
# disk cache and HTTP
# ---------------------------------------------------------------------------


def _cache_read(path: Path, ttl_s: float) -> dict[str, Any] | None:
    try:
        if time.time() - path.stat().st_mtime >= ttl_s:
            return None
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return payload if isinstance(payload, dict) else None


def _cache_write(path: Path, payload: dict[str, Any]) -> None:
    # One temp file per thread: two renders of the same cell must not
    # clobber each other's half-written file.
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass


def _in_parallel(items: list[Any], work: Any) -> list[Any]:
    """``work`` for every item, a few at a time, in the order of ``items``.

    A worker thread starts with an empty context, so the caller's context
    is copied into each one. That is how the host's network rules, which
    it keeps in a context variable, hold for the requests made here."""
    if not items:
        return []
    contexts = [contextvars.copy_context() for _ in items]
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(items))) as pool:
        return list(
            pool.map(lambda pair: pair[0].run(work, pair[1]), zip(contexts, items, strict=True))
        )


def _get(base: str, path: str, token: str, auth: str, timeout: float = HTTP_TIMEOUT_S) -> Any:
    """GET ``base + path`` and parse the JSON answer.

    ``auth`` is ``"Bearer"`` for Floppy's own routes under ``/api/v1/`` and
    ``"Token"`` for its ListenBrainz-shaped ones, which insist on the
    header ListenBrainz clients send."""
    request = urllib.request.Request(
        base + path,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "Authorization": f"{auth} {token}",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        if err.code in (401, 403):
            raise UpstreamError("NO_ACCESS") from None
        if err.code == 404:
            raise UpstreamError("NOT_FOUND") from None
        raise UpstreamError(f"HTTP_{err.code}") from None
    except (urllib.error.URLError, OSError):
        raise UpstreamError("UNREACHABLE") from None
    except ValueError:
        raise UpstreamError("BAD_REPLY") from None


def _cached(
    base: str,
    path: str,
    token: str,
    auth: str,
    ttl_s: float,
    data_dir: Path,
    fresh: bool,
    timeout: float = HTTP_TIMEOUT_S,
) -> tuple[Any, bool]:
    """``(answer, stale)`` for one request, reused for ``ttl_s``. When
    Floppy fails, the last answer is returned, however old, within
    STALE_OK_S."""
    cache = data_dir / f"api_{hashlib.sha1(path.encode('utf-8')).hexdigest()[:16]}.json"
    if not fresh:
        hit = _cache_read(cache, ttl_s)
        if hit is not None and "payload" in hit:
            return hit["payload"], False
    try:
        payload = _get(base, path, token, auth, timeout)
    except UpstreamError:
        old = _cache_read(cache, STALE_OK_S)
        if old is None or "payload" not in old:
            raise
        return old["payload"], True
    _cache_write(cache, {"fetched_at": time.time(), "payload": payload})
    return payload, False


# ---------------------------------------------------------------------------
# covers
# ---------------------------------------------------------------------------


def _fetch_image(url: str) -> bytes | None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "image/*", "Accept-Encoding": "identity"},
    )
    try:
        with urllib.request.urlopen(request, timeout=COVER_TIMEOUT_S) as response:
            data = response.read(COVER_MAX_BYTES + 1)
    except (urllib.error.URLError, OSError, ValueError):
        return None
    return data if 0 < len(data) <= COVER_MAX_BYTES else None


def _shrink(raw: bytes, px: int) -> bytes | None:
    """A square grey JPEG of ``px`` pixels, cut from the middle. None when
    Pillow is missing or the picture can't be read."""
    try:
        from PIL import Image, ImageOps
    except ImportError:
        return None
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.width < 16 or source.height < 16:
                return None
            # A touch of contrast: most covers are mid-grey once the
            # colour is gone, and a panel shows mid-grey as a dull dither.
            picture = ImageOps.autocontrast(source.convert("L"), cutoff=1)
            side = min(picture.width, picture.height)
            picture = ImageOps.fit(picture, (side, side), method=Image.Resampling.LANCZOS)
            picture = picture.resize((px, px), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            picture.save(out, format="JPEG", quality=72, optimize=True)
            return out.getvalue()
    except (OSError, ValueError):
        return None


def _cover(url: Any, px: int, data_dir: Path, fresh: bool) -> str | None:
    """The cover at ``url`` as a data URI, or None."""
    if not isinstance(url, str) or not re.match(r"^https?://", url):
        return None
    folder = data_dir / "covers"
    stem = f"{hashlib.sha1(url.encode('utf-8')).hexdigest()[:20]}_{px}"
    done = folder / f"{stem}.jpg"
    missed = folder / f"{stem}.miss"
    if not fresh:
        for path, ttl in ((done, COVER_TTL_S), (missed, COVER_MISS_TTL_S)):
            try:
                if path.is_file() and time.time() - path.stat().st_mtime < ttl:
                    if path == done:
                        return "data:image/jpeg;base64," + base64.b64encode(
                            path.read_bytes()
                        ).decode("ascii")
                    return None
            except OSError:
                continue
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    jpeg = _shrink(_fetch_image(url) or b"", px)
    if jpeg is None:
        _cache_write(missed, {"fetched_at": time.time()})
        return None
    try:
        tmp = done.with_name(f"{done.name}.{threading.get_ident()}.tmp")
        tmp.write_bytes(jpeg)
        tmp.replace(done)
    except OSError:
        pass
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")


def _with_covers(
    items: list[dict[str, Any]], px: int, data_dir: Path, fresh: bool
) -> None:
    """Fill ``cover`` on every item that names a picture address. A cover
    is decoration: failing to load one is not an error."""

    def load(item: dict[str, Any]) -> None:
        url = item.pop("_cover_url", None)
        item["cover"] = _cover(url, px, data_dir, fresh) if url else None

    _in_parallel(items, load)


# ---------------------------------------------------------------------------
# the four modes
# ---------------------------------------------------------------------------


def _epoch(value: Any) -> int | None:
    """Unix seconds of an ISO date-time that carries its own offset."""
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return int(parsed.timestamp())


def _genres(album: dict[str, Any]) -> list[str]:
    # Floppy ends a long list with a literal "...8 more".
    return [
        _text(genre)
        for genre in album.get("genres") or []
        if isinstance(genre, str) and not genre.startswith("...")
    ][:3]


def _year(album: dict[str, Any]) -> int | None:
    match = re.match(r"^(\d{4})", str(album.get("release_date") or ""))
    return int(match.group(1)) if match else None


def _album_item(album: dict[str, Any]) -> dict[str, Any]:
    tracker = album.get("tracker") if isinstance(album.get("tracker"), dict) else {}
    score = tracker.get("score")
    try:
        score = float(score) if score is not None and score != "" else None
    except (TypeError, ValueError):
        score = None
    return {
        "kind": "album",
        "id": album.get("id"),
        "title": _text(album.get("title")) or "Untitled",
        "artist": _text(album.get("artist_name")),
        "artist_id": album.get("artist_id"),
        "year": _year(album),
        "release_type": _text(album.get("release_type")),
        "status": _text(tracker.get("status")),
        "score": score,
        "genres": _genres(album),
        "_cover_url": album.get("image"),
    }


def _recent(
    base: str, token: str, count: int, media: list[str], data_dir: Path, fresh: bool
) -> dict[str, Any]:
    """The newest plays of the chosen media, newest first.

    Floppy's history comes grouped by day. A track heard twice in a row,
    or three episodes of one show in an evening, is one row that says how
    many."""
    # Days of history to read. Music fills a day quickly; a film or an
    # episode every few days needs a longer window to fill the list.
    days = min(60, max(4, count * 4))
    types = ",".join(media) or "music"
    payload, stale = _cached(
        base, f"/api/v1/history/?types={urllib.parse.quote(types)}&limit={days}",
        token, "Bearer", RECENT_TTL_S, data_dir, fresh,
    )
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise UpstreamError("BAD_REPLY")
    items: list[dict[str, Any]] = []
    index: dict[tuple[Any, str], dict[str, Any]] = {}
    for day in payload["results"]:
        for entry in (day.get("entries") or []) if isinstance(day, dict) else []:
            if not isinstance(entry, dict):
                continue
            kind = MEDIA.get(str(entry.get("media_type") or ""), "")
            if not kind:
                continue
            show = entry.get("show") if isinstance(entry.get("show"), dict) else {}
            album = entry.get("album") if isinstance(entry.get("album"), dict) else {}
            title = _text(entry.get("display_title") or entry.get("title")) or _text(
                show.get("title") or album.get("title")
            ) or "Untitled"
            # Episodes of one show belong together, so do tracks by album
            # and title, and the same podcast episode heard in several
            # sittings; a film or a book is one entry on its own.
            if kind == "episode":
                key = ("show", show.get("id"), "")
            elif kind == "track":
                key = ("album", album.get("id"), _norm(title))
            elif kind == "podcast":
                key = ("podcast", show.get("id"), _norm(title))
            else:
                key = ("one", len(index), "")
            plays = _int(entry.get("play_count"), 1, 1, 9999)
            if key in index:
                index[key]["plays"] += plays
                continue
            picture = entry.get("poster") or album.get("image") or show.get("image")
            if not isinstance(picture, str) or not re.match(r"^https?://", picture):
                picture = None
            genres = [
                _text(genre)
                for genre in entry.get("genres") or []
                if isinstance(genre, str) and not genre.startswith("...")
            ][:2]
            item = {
                "kind": kind,
                "id": (entry.get("item") or {}).get("id") if isinstance(entry.get("item"), dict) else None,
                "title": title,
                # The name of what it belongs to: a show, an artist.
                "artist": _text(show.get("title") or entry.get("artist_name") or album.get("artist_name")),
                "album": _text(album.get("title")),
                "album_id": album.get("id"),
                # "S01E02" for an episode.
                "label": _text(entry.get("episode_label")),
                "genres": genres,
                "status": _text(entry.get("status")),
                "ts": _epoch(entry.get("played_at_local")) or _epoch(entry.get("end_date")),
                "plays": plays,
                "_cover_url": picture,
            }
            index[key] = item
            items.append(item)
    items = items[:count]
    _with_covers(items, COVER_PX, data_dir, fresh)
    return {"items": items, "stale": stale}


def _library_query(status: str, min_rating: int) -> str:
    query = ""
    if status:
        query += "&status=" + urllib.parse.quote(status)
    if min_rating > 0:
        query += f"&rating_min={min_rating}"
    return query


def _passes(album: dict[str, Any], kinds: str, covers_only: bool) -> bool:
    if kinds != "any" and KINDS[kinds] not in str(album.get("release_type") or ""):
        return False
    if covers_only and not album.get("image"):
        return False
    return bool(_text(album.get("title")) or album.get("id") is not None)


def _library(
    base: str,
    token: str,
    want: int,
    status: str,
    min_rating: int,
    kinds: str,
    covers_only: bool,
    rng: random.Random,
    data_dir: Path,
    fresh: bool,
) -> dict[str, Any]:
    """``want`` albums from the tracked library, no two by one artist.

    The library is asked for pages at random offsets, which keeps one
    request small however large the library grows, and the first album
    of an artist is kept so that a block of ids, which Floppy assigns
    artist by artist, doesn't turn into a band's discography."""
    suffix = _library_query(status, min_rating)
    stale = False
    head, old = _cached(
        base, f"/api/v1/music/albums/?limit=1{suffix}", token, "Bearer", LIBRARY_TTL_S,
        data_dir, fresh,
    )
    stale = stale or old
    pagination = head.get("pagination") if isinstance(head, dict) else None
    total = _int((pagination or {}).get("total"), 0, 0, 10_000_000)
    if total <= 0:
        return {"items": [], "stale": stale, "total": 0}

    by_artist: dict[Any, list[dict[str, Any]]] = {}
    pages = 0
    seen_offsets: set[int] = set()
    # Enough artists to choose from, without asking for the whole library.
    while pages < MAX_PAGES and (
        pages == 0 or (len(by_artist) < want * 4 and len(seen_offsets) < max(1, total // PAGE_SIZE))
    ):
        size = min(PAGE_SIZE, total)
        offset = rng.randrange(0, max(1, total - size + 1)) if total > size else 0
        if offset in seen_offsets:
            break
        seen_offsets.add(offset)
        page, old = _cached(
            base, f"/api/v1/music/albums/?limit={size}&offset={offset}{suffix}",
            token, "Bearer", LIBRARY_TTL_S, data_dir, fresh,
        )
        stale = stale or old
        pages += 1
        results = page.get("results") if isinstance(page, dict) else None
        for album in results or []:
            if not isinstance(album, dict):
                continue
            if _passes(album, kinds, covers_only):
                by_artist.setdefault(album.get("artist_id"), []).append(album)
        if total <= size:
            break

    # The choice is random among the artists that were read, but those
    # with a cover come first: a wall of placeholders reads like a widget
    # that failed to load. Only when the pages hold none without a cover
    # does an album without one appear.
    artists = list(by_artist)
    rng.shuffle(artists)
    artists.sort(key=lambda artist: not any(album.get("image") for album in by_artist[artist]))
    items = []
    for artist in artists[:want]:
        with_cover = [album for album in by_artist[artist] if album.get("image")]
        items.append(_album_item(rng.choice(with_cover or by_artist[artist])))
    _with_covers(items, COVER_PX_LARGE if want == 1 else COVER_PX, data_dir, fresh)
    return {"items": items, "stale": stale, "total": total}


# Floppy's tracker status, by the number its media list answers with.
STATUS_BY_CODE = {0: "Planning", 1: "In progress", 2: "Paused", 3: "Completed", 4: "Dropped"}
# The media the library modes can draw from, and the kind an entry gets.
LIBRARY_MEDIA = ("music", "movie", "tv", "podcast", "book", "comic", "game", "boardgame", "anime")


def _http_image(value: Any) -> str | None:
    return value if isinstance(value, str) and re.match(r"^https?://", value) else None


def _title_item(row: dict[str, Any], kind: str) -> dict[str, Any]:
    """One tracked film, series, book, game or podcast show, as the media
    list answers it (podcast shows come in the same shape, flatter)."""
    item = row.get("item") if isinstance(row.get("item"), dict) else {}
    title = _text(item.get("title") or row.get("title")) or "Untitled"
    authors = [
        _text(name)
        for name in (item.get("authors") or ([row["author"]] if row.get("author") else []))
        if isinstance(name, str)
    ]
    status = row.get("status")
    status = STATUS_BY_CODE.get(status, "") if isinstance(status, int) else _text(status)
    score = row.get("score")
    try:
        score = float(score) if score not in (None, "") else None
    except (TypeError, ValueError):
        score = None
    next_episode = row.get("next_episode") if isinstance(row.get("next_episode"), dict) else {}
    year = None
    match = re.match(r"^(\d{4})", str(item.get("release_datetime") or row.get("release_datetime") or ""))
    if match:
        year = int(match.group(1))
    return {
        "kind": kind,
        "id": row.get("id"),
        "title": title,
        "artist": ", ".join(authors[:3]) + ("…" if len(authors) > 3 else ""),
        "label": _text(next_episode.get("episode_code")),
        "year": year,
        "status": status,
        "score": score,
        "genres": _genres(item)[:3],
        "_cover_url": _http_image(item.get("image") or item.get("card_image") or row.get("image")),
    }


def _titles(
    base: str,
    token: str,
    kind: str,
    want: int,
    status: str,
    min_rating: int,
    covers_only: bool,
    rng: random.Random,
    data_dir: Path,
    fresh: bool,
) -> dict[str, Any]:
    """``want`` tracked titles of one medium (anything but music), read
    from a page at a random offset. A small library, such as a dozen
    books, is read whole so that no title comes twice."""
    route = "/api/v1/podcasts/shows/" if kind == "podcast" else f"/api/v1/media/{kind}/"
    suffix = "" if kind == "podcast" else _library_query(status, min_rating)
    head, old = _cached(base, f"{route}?limit=1{suffix}", token, "Bearer", LIBRARY_TTL_S, data_dir, fresh)
    total = _int((head.get("pagination") or {}).get("total") if isinstance(head, dict) else 0, 0, 0, 10_000_000)
    if total <= 0:
        return {"items": [], "stale": old, "total": 0}
    size = min(PAGE_SIZE, total, max(want * 3, 12))
    offset = rng.randrange(0, max(1, total - size + 1)) if total > size else 0
    page, old2 = _cached(
        base, f"{route}?limit={size}&offset={offset}{suffix}", token, "Bearer", LIBRARY_TTL_S, data_dir, fresh
    )
    rows = [r for r in (page.get("results") or []) if isinstance(r, dict)] if isinstance(page, dict) else []
    items = [_title_item(row, kind) for row in rows]
    items = [it for it in items if not covers_only or it["_cover_url"]]
    # Podcast shows have no cover for most; the preference below would
    # leave them out entirely, so it is only applied where covers are usual.
    if kind != "podcast":
        rng.shuffle(items)
        items.sort(key=lambda it: not it["_cover_url"])
    else:
        rng.shuffle(items)
    items = items[:want]
    _with_covers(items, COVER_PX_LARGE if want == 1 else COVER_PX, data_dir, fresh)
    return {"items": items, "stale": old or old2, "total": total}


def _draw_media(want: int, media: list[str], rng: random.Random) -> list[str]:
    """Which medium each of the ``want`` places draws from: the chosen
    media in turn, in a random order, so a mixed library shows a mix."""
    chosen = [m for m in media if m in LIBRARY_MEDIA] or ["music"]
    drawn: list[str] = []
    while len(drawn) < want:
        batch = list(chosen)
        rng.shuffle(batch)
        drawn.extend(batch)
    return drawn[:want]


def _medium_of(item: dict[str, Any]) -> str:
    return "music" if item.get("kind") == "album" else str(item.get("kind") or "")


def _pick_library(
    base: str,
    token: str,
    want: int,
    media: list[str],
    status: str,
    min_rating: int,
    kinds: str,
    covers_only: bool,
    seed: str,
    data_dir: Path,
    fresh: bool,
) -> dict[str, Any]:
    """``want`` titles for the library views, drawn from the media chosen.

    Each medium fills as many places as it was dealt, and the media are
    read at the same time, so a mixed library doesn't take five times a
    music one. A medium with a small library, or none that passes the
    filters, hands its places on to the others, so one empty shelf
    doesn't leave the cell half bare."""
    chosen = [m for m in media if m in LIBRARY_MEDIA] or ["music"]
    dealt: dict[str, int] = {}
    # Its own stream per medium: the order the media are read in must
    # not change what any one of them draws.
    rng = random.Random(int.from_bytes(hashlib.sha1(seed.encode("utf-8")).digest(), "big"))
    for medium in _draw_media(want, chosen, rng):
        dealt[medium] = dealt.get(medium, 0) + 1
    seen: set[tuple[str, Any]] = set()
    state = {"stale": False}

    def draw(request: tuple[str, int, int]) -> list[dict[str, Any]]:
        medium, count, attempt = request
        stream = random.Random(int.from_bytes(
            hashlib.sha1(f"{seed}|{medium}|{attempt}".encode("utf-8")).digest(), "big"
        ))
        found = (
            _library(base, token, count, status, min_rating, kinds, covers_only, stream, data_dir, fresh)
            if medium == "music"
            else _titles(base, token, medium, count, status, min_rating, covers_only, stream, data_dir, fresh)
        )
        state["stale"] = state["stale"] or bool(found.get("stale"))
        return [it for it in found["items"] if (medium, it.get("id")) not in seen]

    items: list[dict[str, Any]] = []
    # The places dealt come first. While places stay open, every medium
    # gets another try with a fresh stream and asks for more than is
    # open, because a try that lands on titles already chosen must not
    # leave the cell short. A pass that adds nothing ends the tries.
    for attempt in range(5):
        open_places = want - len(items)
        if open_places <= 0:
            break
        requests = []
        for medium in dict.fromkeys([*dealt, *chosen]):
            if attempt == 0:
                count = dealt.get(medium, 0)
            else:
                chosen_already = sum(1 for m, _ in seen if m == medium)
                count = min(open_places + chosen_already, want)
            if count > 0:
                requests.append((medium, count, attempt))
        if not requests:
            break
        dealt = {}
        before = len(items)
        for (medium, count, _attempt), got in zip(requests, _in_parallel(requests, draw), strict=True):
            for it in got[:count]:
                seen.add((medium, it.get("id")))
                items.append(it)
        if len(items) == before:
            break
    rng.shuffle(items)
    return {"items": items[:want], "stale": state["stale"]}


def _username(base: str, token: str, data_dir: Path, fresh: bool) -> str:
    """Whose token this is: the statistics routes are addressed by name."""
    payload, _ = _cached(
        base, "/apis/listenbrainz/1/validate-token/", token, "Token", USER_TTL_S, data_dir, fresh
    )
    name = payload.get("user_name") if isinstance(payload, dict) else None
    if not isinstance(name, str) or not name:
        raise UpstreamError("NO_USER")
    return name


def _top(
    base: str, token: str, what: str, range_key: str, count: int, data_dir: Path, fresh: bool
) -> dict[str, Any]:
    user = urllib.parse.quote(_username(base, token, data_dir, fresh), safe="")
    payload, stale = _cached(
        base, f"/apis/listenbrainz/1/stats/user/{user}/{what}/?count={count}&range={RANGES[range_key]}",
        token, "Token", TOP_TTL_S, data_dir, fresh, STATS_TIMEOUT_S,
    )
    body = payload.get("payload") if isinstance(payload, dict) else None
    # Floppy names the list "release_groups", though the route says otherwise.
    rows = body.get(what.replace("-", "_")) if isinstance(body, dict) else None
    if not isinstance(rows, list):
        raise UpstreamError("BAD_REPLY")
    items = []
    for rank, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            continue
        title = _text(row.get("release_group_name" if what == "release-groups" else "artist_name"))
        if not title:
            continue
        items.append(
            {
                "kind": "album" if what == "release-groups" else "artist",
                "title": title,
                "artist": _text(row.get("artist_name")) if what == "release-groups" else "",
                "plays": _int(row.get("listen_count"), 0, 0, 10**9),
                "rank": rank,
            }
        )
    return {"items": items[:count], "stale": stale}


# ---------------------------------------------------------------------------
# demo payload
# ---------------------------------------------------------------------------


def _demo(mode: str, count: int) -> dict[str, Any]:
    """Invented records, so the widget has something to show before setup."""
    now = int(time.time())
    albums = [
        ("Northlight", "The Long Way Home", 2019, "Album", "In progress", ["Indie", "Folk"]),
        ("Mara Voss", "Paper Boats", 2024, "Album", "Planning", ["Singer-Songwriter"]),
        ("Tide Pool", "Undertow", 2021, "EP", "Completed", ["Shoegaze"]),
        ("The Cartographers", "Field Notes", 2016, "Album", "In progress", ["Indie Rock"]),
        ("Otto Brandt Trio", "Late Set", 2023, "Album", "Completed", ["Jazz"]),
        ("Nova Line", "Parallel", 2022, "Single", "Planning", ["Electronic"]),
    ]
    if mode == "top":
        rows = [("Nova Line", "", 214), ("Northlight", "", 187), ("Otto Brandt Trio", "", 132),
                ("Mara Voss", "", 98), ("Tide Pool", "", 61)]
        items = [{"kind": "artist", "title": a, "artist": b, "plays": n, "rank": i + 1}
                 for i, (a, b, n) in enumerate(rows)]
        return {"items": items[:count], "demo": True}
    if mode == "recent":
        demo_rows = [
            ("track", "Harbour", "Northlight", "The Long Way Home", "", ["Indie"], 0, 1),
            ("episode", "The Cap Table", "Example Valley", "", "S01E02", ["Comedy"], 1, 1),
            ("movie", "The Long Way Home", "", "", "", ["Drama"], 2, 1),
            ("podcast", "Paper Boats, episode 12", "Slow Radio", "", "", [], 4, 1),
            ("track", "Undertow", "Tide Pool", "Undertow", "", ["Shoegaze"], 7, 2),
            ("book", "Field Notes", "", "", "", [], 26, 1),
        ]
        items = [
            {"kind": k, "title": ti, "artist": a, "album": al, "label": la, "genres": g,
             "status": "", "ts": now - h * 3600, "plays": p, "cover": None}
            for k, ti, a, al, la, g, h, p in demo_rows
        ]
        return {"items": items[:count], "demo": True}
    items = [_album_item(
        {"id": i, "title": al, "artist_name": a, "artist_id": i, "release_date": str(y),
         "release_type": k, "tracker": {"status": s, "score": None}, "genres": _g}
    ) for i, (a, al, y, k, s, _g) in enumerate(albums)]
    items.extend([
        {"kind": "movie", "id": 90, "title": "The Long Way Home", "artist": "", "label": "", "year": 2019,
         "status": "Planning", "score": None, "genres": ["Drama"], "cover": None},
        {"kind": "tv", "id": 91, "title": "Example Valley", "artist": "", "label": "S01E03", "year": 2022,
         "status": "In progress", "score": 8.0, "genres": ["Comedy"], "cover": None},
    ])
    for item in items:
        item["cover"] = None
    return {"items": items[: 1 if mode == "pick" else count], "demo": True}


# ---------------------------------------------------------------------------
# entry point
# ---------------------------------------------------------------------------


def _period(rotate: str) -> str:
    if rotate == "render":
        return f"{time.time():.3f}"
    if rotate == "hour":
        return time.strftime("%Y-%m-%d %H")
    return time.strftime("%Y-%m-%d")


def _fetch(options: dict[str, Any], settings: dict[str, Any], ctx: dict[str, Any]) -> dict[str, Any]:
    mode = _choice(options.get("mode"), MODES, "recent")
    count = _int(options.get("count"), 5, 1, MAX_ITEMS)
    data_dir = Path(ctx.get("data_dir") or ".")
    data_dir.mkdir(parents=True, exist_ok=True)
    fresh = bool(ctx.get("fresh"))

    base = str(settings.get("base_url") or "").strip().rstrip("/")
    token = str(settings.get("api_token") or "").strip()
    if not base or not token:
        return {**_demo(mode, count), "mode": mode, "count": count}

    if mode == "recent":
        asked = options.get("media")
        if isinstance(asked, str):
            asked = [part.strip() for part in asked.split(",")]
        media = [m for m in dict.fromkeys(str(m) for m in (asked or [])) if m in MEDIA]
        if not media:
            media = list(DEFAULT_MEDIA)
        result = _recent(base, token, count, media, data_dir, fresh)
        if not result["items"] and not result["stale"]:
            raise UpstreamError("NO_PLAYS")
    elif mode in ("shuffle", "pick"):
        rotate = _choice(options.get("rotate"), ROTATES, "day")
        status = str(options.get("status") or "")
        status = status if status in STATUSES else ""
        min_rating = _int(options.get("min_rating"), 0, 0, 10)
        kinds = _choice(options.get("kinds"), tuple(KINDS) + ("any",), "any")
        covers_only = bool(options.get("covers_only"))
        want = 1 if mode == "pick" else count
        asked_media = options.get("library_media")
        if isinstance(asked_media, str):
            asked_media = [part.strip() for part in asked_media.split(",")]
        library_media = [m for m in dict.fromkeys(str(m) for m in (asked_media or [])) if m in LIBRARY_MEDIA]
        if not library_media:
            library_media = list(DEFAULT_LIBRARY_MEDIA)
        # The same seed gives the same picks, so a panel that refreshes
        # every few minutes keeps its answer until the hour or day turns.
        seed = "|".join((
            mode, _period(rotate), str(want), status, str(min_rating), kinds,
            "1" if covers_only else "0", ",".join(library_media), str(ctx.get("placement_id") or ""),
        ))
        result = _pick_library(
            base, token, want, library_media, status, min_rating, kinds, covers_only, seed, data_dir, fresh
        )
        result["media"] = library_media
        if not result["items"] and not result["stale"]:
            raise UpstreamError("NO_LIBRARY")
    else:
        what = "release-groups" if options.get("top_what") == "albums" else "artists"
        result = _top(
            base, token, what, _choice(options.get("range"), tuple(RANGES), "all"),
            count, data_dir, fresh,
        )
        if not result["items"] and not result["stale"]:
            raise UpstreamError("NO_PLAYS")

    return {**result, "mode": mode, "count": count, "demo": False}


def _message(err: UpstreamError) -> str:
    key = str(err)
    if key in MSG:
        return MSG[key]
    if key.startswith("HTTP_"):
        return f"Floppy answered with HTTP {key[5:]}."
    return MSG["BAD_REPLY"]


def fetch(
    options: dict[str, Any], settings: dict[str, Any], *, ctx: dict[str, Any]
) -> dict[str, Any]:
    """The cell's data. Returns ``{"error": "..."}`` instead of raising."""
    try:
        return _fetch(options, settings, ctx)
    except UpstreamError as err:
        return {"error": _message(err), "mode": _choice(options.get("mode"), MODES, "recent")}
    except Exception as err:  # never raise: the cell shows the text
        return {"error": f"Couldn't load from Floppy right now ({type(err).__name__}: {err})."}
