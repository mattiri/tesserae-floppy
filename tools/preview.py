"""Render the widget the way Tesserae's composer would, in headless Chrome.

Starts a small local server that serves a harness page and the widget files
under ``/plugins/floppy_media/``. Tesserae's own stylesheets and icons come
from a cache (``preview/static-cache/``) that is fetched once from a Tesserae
server, or copied from another widget project's cache; the Inter font comes
from a Tesserae source checkout. The harness builds the same cell markup as
``compose.html``, calls the widget's ``render()`` with a ``ctx`` like the
composer's, and Chrome takes a screenshot.

Usage:
    python3 tools/preview.py --out preview/sheet.png [--cells 1200x800,640x400]
                            [--options '{"mode": "shuffle"}'] [--locale de]
                            [--settings '{"base_url": ..., "api_token": ...}']
                            [--sample | --demo | --standin]
                            [--server http://127.0.0.1:8765] [--tesserae-src PATH]
                            [--solo]

The data comes from the widget's own ``fetch()`` with ``--options``: the
sample of ``plugin.json`` (``--sample``, the default), the demo payload of
an unconfigured widget (``--demo``), a Floppy named in ``--settings``, or
the invented Floppy of ``tests/test_server.py`` (``--standin``), whose
covers are drawn here. That last one is what the screenshots for the
catalog are made of, so no real library is in them.
Covers need Pillow, which Tesserae brings along: run it with the
interpreter of a Tesserae checkout when pictures are wanted.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.request
from typing import Any
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "preview" / "static-cache"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PROFILE = ROOT / "preview" / "chrome-profile"
SIZES = {"xs": 200, "sm": 400, "md": 700}  # longer side -> size token, as composer.js

sys.path.insert(0, str(ROOT))
import server as widget_server  # noqa: E402


def size_token(w: int, h: int) -> str:
    longest = max(w, h)
    for name, limit in SIZES.items():
        if longest <= limit:
            return name
    return "lg"


def harness(cells: list[dict], solo: bool) -> str:
    body_css = "margin:0" if solo else "display:flex;flex-wrap:wrap;align-items:flex-start;gap:20px;padding:20px"
    label = "false" if solo else "true"
    theme, style = THEME, STYLE
    return f"""<!doctype html>
<html><head><meta charset="utf-8">
<link rel="stylesheet" href="/static/icons/phosphor/bold/style.css">
<link rel="stylesheet" href="/static/style/spectra-tokens.css">
<link rel="stylesheet" href="/static/style/spectra-styles.css">
<style>
  @font-face {{ font-family: "Inter"; font-weight: 400; src: url("/plugins/fonts_core/static/inter/400.woff2") format("woff2"); }}
  @font-face {{ font-family: "Inter"; font-weight: 700; src: url("/plugins/fonts_core/static/inter/700.woff2") format("woff2"); }}
  @font-face {{ font-family: "Inter"; font-weight: 800; src: url("/plugins/fonts_core/static/inter/800.woff2") format("woff2"); }}
  html, body {{ margin: 0; padding: 0; }}
  body {{ font-family: "Inter", system-ui, sans-serif; background: {"transparent" if solo else "#555"}; }}
  .sheet {{ {body_css}; }}
  .cell {{ position: relative; box-sizing: border-box; overflow: hidden; }}
  .cell-content {{ position: absolute; top: 0; left: 0; width: 100%; height: 100%; container-type: size; }}
  .tag {{
    position: absolute; left: 0; bottom: 0; z-index: 3; padding: 2px 5px;
    font: 11px/1.3 Menlo, monospace; background: #000; color: #fff;
  }}
</style></head>
<body data-theme="{theme}" data-style="{style}">
<div class="sheet" id="sheet"></div>
<script type="module">
  const cells = {json.dumps(cells)};
  const sheet = document.getElementById("sheet");
  const mod = await import("/plugins/floppy_media/client.js");
  for (const spec of cells) {{
    const frame = document.createElement("div");
    frame.className = "frame";
    const cell = document.createElement("div");
    cell.className = "cell";
    cell.style.width = spec.ctx.cell.w + "px";
    cell.style.height = spec.ctx.cell.h + "px";
    const content = document.createElement("div");
    content.className = "cell-content";
    cell.appendChild(content);
    frame.appendChild(cell);
    if ({label}) {{
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = spec.label;
      frame.appendChild(tag);
    }}
    sheet.appendChild(frame);
    const strings = spec.ctx.strings;
    spec.ctx.t = (key, fallback) => strings[key] ?? fallback ?? key;
    try {{
      await mod.default(content.attachShadow({{ mode: "open" }}), spec.ctx);
    }} catch (err) {{
      content.textContent = "render failed: " + err;
      console.error(err);
    }}
  }}
  await document.fonts.ready;
  window.__done = true;
</script>
</body></html>
"""


THEME, STYLE = "light", "standard"


class Handler(BaseHTTPRequestHandler):
    origin = ""
    page = ""
    tesserae_src = Path("")

    def log_message(self, *args: object) -> None:  # quiet
        pass

    def _send(self, body: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _ctype(self, suffix: str) -> str:
        return {".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
                ".woff2": "font/woff2", ".woff": "font/woff", ".json": "application/json",
                ".svg": "image/svg+xml"}.get(suffix, "application/octet-stream")

    def do_GET(self) -> None:  # noqa: N802
        path = unquote(urlparse(self.path).path)
        if path in ("/", "/index.html"):
            return self._send(self.page.encode("utf-8"), "text/html; charset=utf-8")
        if path.startswith("/plugins/floppy_media/"):
            local = ROOT / path[len("/plugins/floppy_media/"):]
            if local.is_file():
                return self._send(local.read_bytes(), self._ctype(local.suffix))
            self.send_error(404)
            return
        if path.startswith("/static/") or path.startswith("/plugins/"):
            cached = CACHE / path.lstrip("/")
            if not cached.is_file():
                source = self.tesserae_src / path.lstrip("/")
                try:
                    if source.is_file():
                        body = source.read_bytes()
                    else:
                        with urllib.request.urlopen(self.origin + path, timeout=20) as resp:
                            body = resp.read()
                except Exception as err:  # noqa: BLE001
                    self.send_error(502, str(err))
                    return
                cached.parent.mkdir(parents=True, exist_ok=True)
                cached.write_bytes(body)
            return self._send(cached.read_bytes(), self._ctype(cached.suffix))
        self.send_error(404)


def standin_image(url: str) -> bytes:
    """A cover for the stand-in Floppy: a flat design in two shades, chosen
    by the address, so every title keeps its own."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return b""
    digest = hashlib.sha1(url.encode("utf-8")).digest()
    paper, ink = 60 + digest[0] % 3 * 60, 20 + digest[1] % 3 * 40
    picture = Image.new("RGB", (480, 480), (paper, paper - 10, paper - 20))
    draw = ImageDraw.Draw(picture)
    shape = digest[2] % 3
    colour = (ink, ink, ink + 20)
    if shape == 0:  # a disc
        draw.ellipse((90, 90, 390, 390), fill=colour)
        draw.ellipse((200, 200, 280, 280), fill=(paper, paper - 10, paper - 20))
    elif shape == 1:  # a band
        draw.rectangle((0, 170, 480, 310), fill=colour)
        draw.rectangle((60, 0, 200, 480), fill=(paper + 30, paper + 20, paper))
    else:  # diagonals
        for n in range(-6, 7):
            draw.line((n * 90, 0, n * 90 + 240, 480), fill=colour, width=26)
    out = io.BytesIO()
    picture.save(out, format="JPEG", quality=90)
    return out.getvalue()


def use_standin() -> None:
    """Answer the widget from the stand-in Floppy of the tests."""
    sys.path.insert(0, str(ROOT / "tests"))
    import test_server

    def answer(base: str, path: str, token: str, auth: str, timeout: float = 0) -> Any:
        payload = test_server.answer(path)
        if payload is None:
            raise widget_server.UpstreamError("NOT_FOUND")
        return payload

    widget_server._get = answer
    widget_server._fetch_image = standin_image


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="preview/sheet.png")
    ap.add_argument("--locale", default="de")
    ap.add_argument("--server", default="http://127.0.0.1:8765",
                    help="a Tesserae server to fetch styles from that are not cached")
    ap.add_argument("--tesserae-src", default="",
                    help="a Tesserae source checkout; its static/ and plugins/ folders are used")
    ap.add_argument("--cells", default="1200x1600,1200x800,640x400,180x180")
    ap.add_argument("--options", default="{}", help="the cell options, as JSON")
    ap.add_argument("--settings", default="", help="plugin settings as JSON (base_url, api_token); empty for the sample")
    ap.add_argument("--demo", action="store_true", help="the demo payload of an unconfigured widget")
    ap.add_argument("--standin", action="store_true", help="the invented Floppy of the tests, with drawn covers")
    ap.add_argument("--solo", action="store_true", help="only the cell: no label, no margin")
    ap.add_argument("--theme", default="light")
    ap.add_argument("--style", default="standard")
    args = ap.parse_args()
    global THEME, STYLE
    THEME, STYLE = args.theme, args.style

    cells = [tuple(int(n) for n in c.split("x")) for c in args.cells.split(",")]
    options = json.loads(args.options)
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    # What the editor would have filled in: every option's default.
    for option in manifest["cell_options"]:
        options.setdefault(option["name"], option.get("default"))
    if args.standin:
        use_standin()
        settings = {"base_url": "http://floppy.example:8001", "api_token": "stand-in"}
        cache = tempfile.mkdtemp(prefix="floppy-media-standin-")
        data_fn = lambda: widget_server.fetch(options, settings, ctx={"data_dir": cache, "placement_id": "shot"})
    elif args.demo:
        settings, data_fn = {}, lambda: widget_server.fetch(options, {}, ctx={})
    elif args.settings or os.environ.get("FLOPPY_SETTINGS"):
        # The token can come from the environment, so it never shows in a
        # process list.
        settings = json.loads(args.settings or os.environ["FLOPPY_SETTINGS"])
        cache = tempfile.mkdtemp(prefix="floppy-media-preview-")
        data_fn = lambda: widget_server.fetch(options, settings, ctx={"data_dir": cache})
    else:
        settings = {}
        import copy
        sample = copy.deepcopy(manifest["data_schema"]["sample"])
        sample["mode"] = options.get("mode", sample["mode"])
        data_fn = lambda: copy.deepcopy(sample)
    strings = json.loads((ROOT / "strings" / f"{args.locale.split('-')[0]}.json").read_text(encoding="utf-8"))

    specs = []
    for index, (w, h) in enumerate(cells):
        data = data_fn()
        specs.append({
            "ctx": {
                "cell": {"w": w, "h": h, "size": size_token(w, h), "plugin": "floppy_media",
                         "plugin_id": "floppy_media", "options": options},
                "panel": {"w": w, "h": h, "portrait": h > w},
                "font": {"family": "Inter", "weight": 400},
                "data": data,
                "locale": args.locale,
                "strings": strings,
                "preview": False,
            },
            "label": f"{w}x{h}",
        })

    width, height = 1600, 1200
    if args.solo and len(specs) == 1:
        width, height = specs[0]["ctx"]["cell"]["w"], specs[0]["ctx"]["cell"]["h"]
    elif len(specs) == 1:
        width, height = specs[0]["ctx"]["cell"]["w"] + 40, specs[0]["ctx"]["cell"]["h"] + 40

    Handler.origin = args.server
    Handler.tesserae_src = Path(args.tesserae_src).expanduser() if args.tesserae_src else Path()
    Handler.page = harness(specs, args.solo)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]

    out = (ROOT / args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--enable-logging=stderr",
        f"--user-data-dir={PROFILE}", f"--window-size={width},{height}",
        "--virtual-time-budget=20000", f"--screenshot={out}", f"http://127.0.0.1:{port}/",
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    httpd.shutdown()
    for line in result.stderr.splitlines():
        if "CONSOLE" in line and ("render failed" in line or "Error" in line):
            print(line[:300], file=sys.stderr)
    print(f"{out} ({out.stat().st_size if out.exists() else 0} bytes)")


if __name__ == "__main__":
    main()
