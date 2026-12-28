// floppy_media: recently played and suggestions from your Floppy.
//
// One list of items, drawn four ways:
//
//   list     .list-body  a row per item: cover, title, a line under it,
//                         and at the end when it was played, its year or
//                         how often it was played.
//   grid     covers in a grid, each with title and artist under it.
//   feature  the first item large (cover beside title and artist), the
//                         rest as a list under it.
//   single   .stat-body  one item alone: all an xs cell holds, and what
//                         the "now" fragment draws.
//
// Which one is used follows the cell size unless the "layout" option
// names one. Covers arrive as server-inlined grey JPEGs; an item without
// one gets a placeholder with an icon. Times are wall-clock times, not
// countdowns: an e-ink frame is still on the wall many minutes after it
// was drawn.

const TITLES = {
  recent: "title_recent",
  shuffle: "title_shuffle",
  pick: "title_pick",
  top: "title_top",
};

// server.py's messages are fixed English sentences. They double as
// stable ids, so a sentence it is known by is looked up here and translated.
const MESSAGE_KEY = {
  "Floppy did not accept the token. Check the address and the API token in the widget settings.": "err_no_access",
  "Floppy has no such page. Check the address in the widget settings.": "err_not_found",
  "Floppy can't be reached right now.": "err_unreachable",
  "Floppy sent an unexpected answer.": "err_bad_reply",
  "Floppy did not say which user the token belongs to.": "err_no_user",
  "Nothing in your library matches these filters.": "err_no_library",
  "Nothing has been played yet.": "err_no_plays",
  "Floppy is not responding right now. Try again later.": "err_down",
};

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

// Only a picture the server inlined reaches an src attribute.
function coverSrc(item) {
  const value = String(item?.cover ?? "");
  return value.startsWith("data:image/jpeg;base64,") ? value : "";
}

// Kinds a library pick can have besides an album.
const LIBRARY_KINDS = new Set(["movie", "tv", "podcast", "book", "comic", "game", "boardgame", "anime"]);

const KIND_ICON = {
  track: "ph-music-notes",
  album: "ph-vinyl-record",
  artist: "ph-microphone-stage",
  movie: "ph-film-slate",
  episode: "ph-television-simple",
  tv: "ph-television",
  anime: "ph-television-simple",
  podcast: "ph-broadcast",
  book: "ph-book-open",
  comic: "ph-books",
  game: "ph-game-controller",
  boardgame: "ph-dice-five",
};

function iconOf(item) {
  return KIND_ICON[item?.kind] || "ph-music-notes";
}

function fill(text, values) {
  return String(text).replace(/\{(\w+)\}/g, (match, key) => (key in values ? String(values[key]) : match));
}

// "14:32" today, "Yesterday 14:32", the weekday before the time within the
// week, the date before it after that. The browser knows the words.
function whenText(ts, t, locale) {
  const seconds = Number(ts);
  if (!Number.isFinite(seconds) || seconds <= 0) return "";
  const date = new Date(seconds * 1000);
  const now = new Date();
  const minutes = Math.round((now.getTime() - date.getTime()) / 60_000);
  if (minutes >= 0 && minutes < 1) return t("just_now", "Just now");
  if (minutes >= 0 && minutes < 60) return fill(t("ago_min", "{n} min ago"), { n: minutes });
  let time;
  try {
    time = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" }).format(date);
  } catch {
    time = `${String(date.getHours()).padStart(2, "0")}:${String(date.getMinutes()).padStart(2, "0")}`;
  }
  const dayNumber = (d) => Math.floor((d.getTime() - d.getTimezoneOffset() * 60_000) / 86_400_000);
  const days = dayNumber(now) - dayNumber(date);
  if (days === 0) return time;
  if (days === 1) return fill(t("yesterday", "Yesterday {time}"), { time });
  const weekday = new Intl.DateTimeFormat(locale, { weekday: "short" }).format(date);
  if (days > 1 && days < 7) return `${weekday} ${time}`;
  const day = new Intl.DateTimeFormat(locale, { day: "numeric", month: "short" }).format(date);
  return `${day} ${time}`;
}

// "12 plays", in the plural the locale asks for.
function playsText(count, t, locale) {
  const n = Math.max(0, Math.round(Number(count) || 0));
  let category = "other";
  try {
    category = new Intl.PluralRules(locale).select(n);
  } catch { /* no plural rules: the base wording */
  }
  const text = t(`plays_${category}`, "") || t("plays", "{n} plays");
  return fill(text, { n });
}

function statusText(status, t) {
  const key = `status.${String(status || "").toLowerCase()}`;
  const text = t(key, "");
  return text || String(status || "");
}

function subline(item, t) {
  const kind = item.kind;
  if (kind === "track") {
    const artist = String(item.artist || "");
    const album = String(item.album || "");
    if (album && album.toLowerCase() !== String(item.title || "").toLowerCase()) {
      return [artist, album].filter(Boolean).join(" · ");
    }
    return artist;
  }
  // What an episode or an episode of a podcast belongs to, with its number.
  if (kind === "episode" || kind === "anime" || kind === "podcast") {
    return [String(item.artist || ""), String(item.label || "")].filter(Boolean).join(" · ");
  }
  if (kind === "album" || kind === "artist") return String(item.artist || "");
  // What a series, a book or a game is by: author, genre, or its status.
  if (LIBRARY_KINDS.has(kind)) {
    return String(item.artist || "") || (Array.isArray(item.genres) && item.genres.length ? item.genres.join(" · ") : "");
  }
  // A film, a book, a game: a genre or its status says what it is.
  if (Array.isArray(item.genres) && item.genres.length) return item.genres.join(" · ");
  if (item.status) return statusText(item.status, t);
  return "";
}

// The right-hand column: when something was played, an album's year, or
// how often a ranking's entry was played.
function sideText(item, t, locale) {
  if (item.kind === "album") {
    if (item.plays !== undefined && item.plays !== null) return playsText(item.plays, t, locale);
    return item.year ? String(item.year) : "";
  }
  if (item.kind === "artist") return playsText(item.plays, t, locale);
  if (item.ts) return whenText(item.ts, t, locale);
  // A title drawn from the library: the next episode waiting, or its year.
  return String(item.label || (item.year ? String(item.year) : ""));
}

function art(item, cls = "") {
  const src = coverSrc(item);
  const name = escapeHtml(cls);
  if (src) return `<div class="fm-art ${name}"><img src="${src}" alt=""></div>`;
  return `<div class="fm-art is-empty ${name}"><i class="ph-bold ${iconOf(item)}"></i></div>`;
}

function row(item, index, t, locale, maxPlays) {
  const ranked = item.rank !== undefined && item.rank !== null;
  const bar = ranked && maxPlays > 0
    ? `<div class="fm-bar"><span style="width:${Math.max(4, Math.round(100 * item.plays / maxPlays))}%"></span></div>`
    : "";
  const extra = !ranked && item.plays > 1 && item.kind !== "podcast" && item.kind !== "book"
    ? `<div class="fm-side-2">${escapeHtml(fill(t("times", "{n}×"), { n: item.plays }))}</div>`
    : "";
  const placeholder = ranked ? "" : art(item);
  return `<div class="list-row fm-row${index % 2 ? " is-zebra" : ""}">${coverSrc(item) ? art(item) : placeholder}
    <div class="fm-main"><div class="fm-title">${escapeHtml(item.title)}</div>
      <div class="fm-sub">${escapeHtml(subline(item, t))}</div>${bar}</div>
    <div class="fm-side"><div class="fm-side-1">${escapeHtml(sideText(item, t, locale))}</div>${extra}</div>
  </div>`;
}

function listBlock(items, t, locale) {
  const plays = items.filter((it) => it.plays !== undefined && it.plays !== null).map((it) => Number(it.plays) || 0);
  const maxPlays = plays.length ? Math.max(...plays) : 0;
  return `<div class="w-body list-body fm-rows">${items.map((it, i) => row(it, i, t, locale, maxPlays)).join("")}</div>`;
}

// A cover wall. How many columns follow from the count and the cell's
// shape, so the covers stay near square without measuring.
function gridBlock(items, w, h, t) {
  const count = Math.max(1, items.length);
  const shape = w > 0 && h > 0 ? w / h : 1.5;
  const cols = Math.max(1, Math.min(count, Math.round(Math.sqrt(count * shape))));
  return `<div class="w-body fm-grid" style="--fm-cols:${cols}">${items.map((it) => `<div class="fm-card">${art(it)}
    <div class="fm-card-title">${escapeHtml(it.title)}</div>
    <div class="fm-card-sub">${escapeHtml(subline(it, t))}</div></div>`).join("")}</div>`;
}

function metaLine(item, t) {
  const parts = [];
  if (item.kind === "album") {
    if (item.year) parts.push(String(item.year));
    if (item.status) parts.push(statusText(item.status, t));
    if (Array.isArray(item.genres) && item.genres.length) parts.push(item.genres.join(" · "));
  }
  return parts.join(" · ");
}

function heroBlock(item, t, locale, tall) {
  // An album's year is in its description line already.
  const side = item.kind === "album" ? "" : sideText(item, t, locale);
  return `<div class="fm-hero${tall ? " is-tall" : ""}">${art(item, "fm-hero-art")}
    <div class="fm-hero-info">
      <div class="fm-kicker">${escapeHtml(t(`kind.${item.kind}`, "Album"))}</div>
      <div class="fm-hero-title">${escapeHtml(item.title)}</div>
      <div class="fm-hero-sub">${escapeHtml(subline(item, t))}</div>
      <div class="fm-hero-meta">${[metaLine(item, t), side].filter(Boolean).join(" · ")}</div>
    </div></div>`;
}

function featureBlock(items, w, h, t, locale) {
  const [first, ...rest] = items;
  const tall = w > 0 && h > 0 && h > w * 1.1;
  const plays = rest.map((it) => Number(it.plays) || 0);
  const maxPlays = Math.max(0, ...plays);
  return `<div class="w-body fm-feature">${heroBlock(first, t, locale, tall)}${rest.length ? `<div class="list-body fm-rest">${rest.map((it, i) => row(it, i, t, locale, maxPlays)).join("")}</div>` : ""}</div>`;
}

function singleBlock(item, t, locale) {
  const meta = [metaLine(item, t), item.kind === "album" ? "" : sideText(item, t, locale)]
    .filter(Boolean).join(" · ");
  return `<div class="w-body stat-body fm-single">${art(item, "fm-single-art")}
    <div class="fm-single-title">${escapeHtml(item.title)}</div>
    <div class="fm-single-sub">${escapeHtml(subline(item, t))}</div>
    ${meta ? `<div class="fm-single-side">${escapeHtml(meta)}</div>` : ""}</div>`;
}

function marksBlock(data, t) {
  const marks = [];
  if (data.stale) marks.push(`<span class="fm-mark is-stale"><i class="ph-bold ph-warning-circle"></i>${escapeHtml(t("stale", "Outdated: showing the last successful load."))}</span>`);
  if (data.demo) marks.push(`<span class="fm-mark"><i class="ph-bold ph-info"></i>${escapeHtml(t("demo", "Demo: enter the Floppy address and the API token in the widget settings."))}</span>`);
  return marks.length ? `<div class="fm-marks">${marks.join("")}</div>` : "";
}

function messageBlock(text, icon, t) {
  return `<div class="w-body fm-message"><i class="ph-bold ${icon}"></i><p>${escapeHtml(text)}</p></div>`;
}

function titleBar(data, options, t, meta) {
  const mode = TITLES[data.mode] ? data.mode : "recent";
  let key = TITLES[mode];
  if (mode === "pick") {
    const onlyMusic = Array.isArray(data.media) && data.media.every((m) => m === "music");
    key = onlyMusic ? "title_pick" : "title_pick_any";
    if (String(options.rotate || "") === "hour") key = onlyMusic ? "title_pick_hour" : "title_pick_any_hour";
  }
  if (mode === "top") key = options.top_what === "albums" ? "title_top_albums" : "title_top_artists";
  const title = String(options.title || "").trim() || t(key, "Floppy");
  // The icon in the title says what the cell shows: the one kind of its
  // entries, or a mixed pile.
  const kinds = new Set((data.items || []).map((it) => it && it.kind).filter(Boolean));
  const icon = kinds.size === 1 ? KIND_ICON[[...kinds][0]] || "ph-music-notes" : "ph-squares-four";
  return `<div class="w-title"><i class="ph-bold ${icon}" style="color:var(--accent-4)"></i><h3>${escapeHtml(title)}</h3>${meta ? `<span class="w-title-meta">${meta}</span>` : ""}</div>`;
}

const STYLE = `
  :host { font-family: inherit; }
  .w-title-meta { white-space: nowrap; }

  /* A cover, or the placeholder that stands in for one. */
  .fm-art {
    flex: 0 0 auto;
    width: var(--fm-art, 2.6em);
    height: var(--fm-art, 2.6em);
    border-radius: var(--radius-0);
    overflow: hidden;
    background: var(--surface-sunken);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .fm-art img { width: 100%; height: 100%; object-fit: cover; display: block; filter: grayscale(1); }
  .fm-art.is-empty .ph-bold { font-size: 1.3em; color: var(--text-muted); }

  .fm-row {
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: var(--space-3);
    padding: var(--space-1) var(--space-2);
  }
  .fm-main { min-width: 0; display: flex; flex-direction: column; gap: 0.05em; }
  .fm-title {
    font-size: var(--fs-body);
    font-weight: var(--fw-semi);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fm-sub {
    font-size: var(--fs-caption);
    font-weight: var(--fw-medium);
    color: var(--text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fm-side { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
  .fm-side-1 { font-size: var(--fs-caption); font-weight: var(--fw-bold); color: var(--text-secondary); }
  .fm-side-2 { font-size: var(--fs-caption); font-weight: var(--fw-bold); color: var(--accent-4); }
  /* How much of the most plays an entry has: one solid bar under the title. */
  .fm-bar {
    height: 0.3em;
    margin-top: 0.2em;
    border-radius: var(--pill-radius, var(--radius-0));
    background: var(--surface-sunken);
    overflow: hidden;
  }
  .fm-bar span { display: block; height: 100%; background: var(--accent-4); border-radius: inherit; }

  /* Cover wall */
  .fm-grid {
    display: grid;
    grid-template-columns: repeat(var(--fm-cols, 3), minmax(0, 1fr));
    grid-auto-rows: minmax(0, 1fr);
    gap: var(--space-3) var(--space-3);
    align-content: stretch;
    min-height: 0;
  }
  .fm-card { display: flex; flex-direction: column; min-width: 0; min-height: 0; gap: 0.1em; text-align: center; }
  .fm-card .fm-art {
    flex: 1 1 auto;
    min-height: 0;
    align-self: center;
    width: auto;
    height: auto;
    max-width: 100%;
    aspect-ratio: 1;
    margin: 0 auto;
  }
  .fm-card-title {
    flex: 0 0 auto;
    font-size: var(--fs-caption);
    font-weight: var(--fw-semi);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fm-card-sub { flex: 0 0 auto; font-size: var(--fs-caption); color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

  /* One item large, the rest under it */
  .fm-feature { display: grid; grid-template-rows: auto minmax(0, 1fr); gap: var(--space-3); min-height: 0; }
  .fm-hero { display: flex; align-items: center; gap: var(--space-4); min-width: 0; }
  .fm-hero.is-tall { flex-direction: column; align-items: flex-start; gap: var(--space-2); }
  .fm-hero-art { width: clamp(4em, 38cqh, 15em); height: clamp(4em, 38cqh, 15em); }
  .is-tall .fm-hero-art { width: clamp(4em, 50cqh, 20em); height: clamp(4em, 50cqh, 20em); }
  .fm-hero-title { font-size: clamp(var(--fs-lead), 5.4cqh, 3.2em); }
  .fm-hero-sub { font-size: clamp(var(--fs-body), 3.6cqh, 2em); }
  .fm-hero-info { min-width: 0; display: flex; flex-direction: column; gap: 0.1em; }
  .fm-kicker {
    font-size: var(--fs-label);
    font-weight: var(--fw-bold);
    letter-spacing: var(--ls-label);
    text-transform: var(--label-transform, uppercase);
    color: var(--accent-4);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .fm-hero-title {
    font-size: var(--fs-lead);
    font-weight: var(--fw-black);
    line-height: var(--lh-snug);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    overflow-wrap: anywhere;
  }
  .fm-hero-sub { font-size: var(--fs-body); font-weight: var(--fw-semi); color: var(--text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fm-hero-meta { font-size: var(--fs-caption); font-weight: var(--fw-bold); color: var(--text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fm-rest { overflow: hidden; }

  /* One item alone */
  .fm-single { align-items: center; text-align: center; }
  .fm-single-art { width: clamp(2.6em, min(34cqmin, 32cqh), 18em); height: clamp(2.6em, min(34cqmin, 32cqh), 18em); }
  /* An xs cell holds a cover, a title and a name; the rest would be cut. */
  .size-xs .fm-single-art { width: clamp(2.4em, min(28cqmin, 28cqh), 18em); height: clamp(2.4em, min(28cqmin, 28cqh), 18em); }
  .size-xs .fm-single-title { -webkit-line-clamp: 1; white-space: nowrap; }
  .size-xs .fm-single-side { display: none; }
  /* A flat cell has the height for one line of title, not two. */
  @container (max-height: 520px) {
    .fm-single-title { -webkit-line-clamp: 1; white-space: nowrap; }
    .fm-single-art { width: min(34cqmin, 26cqh); height: min(34cqmin, 26cqh); }
  }
  .fm-single-art.is-empty .ph-bold { font-size: clamp(1.3em, 10cqmin, 5em); }
  .fm-single-title {
    max-width: 100%;
    font-size: clamp(var(--fs-lead), 6.5cqmin, 4.2em);
    font-weight: var(--fw-black);
    line-height: var(--lh-snug);
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
    overflow: hidden;
    overflow-wrap: anywhere;
    justify-content: center;
  }
  .fm-single-sub { max-width: 100%; font-size: clamp(var(--fs-body), 4.2cqmin, 2.6em); font-weight: var(--fw-medium); color: var(--text-secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .fm-single-side { font-size: clamp(var(--fs-caption), 3.4cqmin, 2em); font-weight: var(--fw-bold); color: var(--text-muted); font-variant-numeric: tabular-nums; }

  /* Notes under the body, and a message in place of it */
  .fm-marks { flex: 0 0 auto; display: flex; flex-direction: column; gap: 0.15em; min-width: 0; }
  .fm-mark {
    display: inline-flex;
    align-items: center;
    gap: 0.3em;
    font-size: var(--fs-caption);
    font-weight: var(--fw-bold);
    color: var(--text-muted);
    overflow-wrap: anywhere;
  }
  .fm-mark .ph-bold { font-size: 1.15em; line-height: 1; flex: 0 0 auto; }
  .fm-mark.is-stale { color: var(--accent-2); }
  .fm-message {
    align-items: center;
    justify-content: center;
    text-align: center;
    color: var(--text-secondary);
  }
  .fm-message .ph-bold { font-size: clamp(1.8em, 12cqmin, 3.5em); line-height: 1; }
  .fm-message p { margin: 0; font-size: var(--fs-body); font-weight: var(--fw-semi); max-width: 30em; overflow-wrap: anywhere; }
`;

function shell(body, size, extra = "") {
  return `
    <link rel="stylesheet" href="/static/style/spectra-widgets.css">
    <style>${STYLE}</style>
    <div class="w size-${escapeHtml(size)}${extra ? ` ${escapeHtml(extra)}` : ""}" data-widget="floppy_media">${body}</div>`;
}

// Rows that don't fit the cell's height are hidden, so the list ends
// cleanly instead of being cut mid-row. Measured once the shell's
// stylesheet is in, since it sets the row's size.
function trim(shadow) {
  const list = shadow.querySelector(".fm-rows, .fm-rest");
  if (!list) return;
  const rows = [...list.querySelectorAll(".fm-row")];
  for (const r of rows) r.style.display = "";
  const bottom = list.getBoundingClientRect().bottom + 1;
  let shown = rows.length;
  rows.forEach((r, i) => {
    if (r.getBoundingClientRect().bottom > bottom) {
      shown = Math.min(shown, i);
    }
  });
  rows.forEach((r, i) => { if (i >= shown) r.style.display = "none"; });
}

async function settle(shadow) {
  const link = shadow.querySelector("link");
  if (link && !link.sheet) {
    await new Promise((resolve) => {
      const done = () => { clearTimeout(timer); resolve(); };
      const timer = setTimeout(done, 1500);
      link.addEventListener("load", done, { once: true });
      link.addEventListener("error", done, { once: true });
    });
  }
  try {
    if (document.fonts?.ready) await document.fonts.ready;
  } catch { /* no font loading to wait for */ }
  trim(shadow);
}

export default async function render(shadow, ctx) {
  const t = (key, fallback) => (ctx?.t ? ctx.t(key, fallback) : fallback);
  const locale = ctx?.locale || "en";
  const data = ctx?.data ?? {};
  const size = ctx?.cell?.size || "md";
  const options = ctx?.cell?.options ?? {};
  const w = Number(ctx?.cell?.w) || 0;
  const h = Number(ctx?.cell?.h) || 0;
  const items = Array.isArray(data.items) ? data.items.filter((it) => it && it.title) : [];
  const fragment = ctx?.fragment || ctx?.cell?.fragment || "full";
  const mode = TITLES[data.mode] ? data.mode : "recent";
  const marks = marksBlock(data, t);

  if (data.error) {
    const key = MESSAGE_KEY[data.error];
    const text = key ? t(key, data.error) : data.error;
    shadow.innerHTML = shell(
      `${size === "xs" ? "" : titleBar(data, options, t)}${messageBlock(text, "ph-warning-circle", t)}`,
      size,
    );
    await settle(shadow);
    return;
  }

  // Fragments: the canvas editor can place one part of the widget on its
  // own. Each fills its box, without a title bar.
  if (fragment === "now") {
    const first = items[0];
    shadow.innerHTML = shell(first ? singleBlock(first, t, locale) : messageBlock(t("empty_recent", "Nothing played yet."), "ph-headphones", t), "xs");
    await settle(shadow);
    return;
  }
  if (fragment === "covers") {
    shadow.innerHTML = shell(items.length ? gridBlock(items, w, h, t) : messageBlock(t("err_no_library", "Nothing in your library matches these filters."), "ph-vinyl-record", t), "md");
    await settle(shadow);
    return;
  }

  const heading = size === "xs" ? "" : titleBar(data, options, t);

  if (!items.length) {
    const text = mode === "recent" || mode === "top" ? t("err_no_plays", "Nothing has been played yet.") : t("err_no_library", "Nothing in your library matches these filters.");
    shadow.innerHTML = shell(`${heading}${messageBlock(text, "ph-headphones", t)}${marks}`, size);
    await settle(shadow);
    return;
  }

  const albumMode = mode === "shuffle" || mode === "pick";
  let layout = ["list", "grid", "feature"].includes(options.layout) ? options.layout : "";
  if (!layout) {
    layout = albumMode && items.length === 1 ? "single"
      : albumMode ? "feature"
      : "list";
  }
  if (size === "xs" || layout === "single") {
    shadow.innerHTML = shell(`${heading}<div class="w-body stat-body fm-single-wrap">${singleBlock(items[0], t, locale)}</div>${marks}`, size);
    await settle(shadow);
    return;
  }
  const body = layout === "grid" ? gridBlock(items, w, h, t)
    : layout === "feature" ? featureBlock(items, w, h, t, locale)
    : listBlock(items, t, locale);
  shadow.innerHTML = shell(`${heading}${body}${marks}`, size);
  await settle(shadow);
}
