"""Render the installed widget by the running Tesserae itself.

Fetches ``GET /api/mcp/widgets/floppy_media/render.png`` for the cell sizes
and the options given, so the picture comes from the real shell: its
stylesheets, fonts and icons. The server's address and token are read the
same way ``tools/install.py`` does and are never printed.

Usage:
    python3 tools/tesserae_render.py [--options '{"mode": "pick"}'] [--sizes lg,md]
                                    [--sample] [--locale de] [--out preview/tesserae]

``--sample`` shows the manifest's sample data; without it the widget runs
with the plugin settings saved in Tesserae (the demo until they are set).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from install import from_mcp_process  # noqa: E402

WIDGET_ID = "floppy_media"
SIZES = {"lg": (1200, 800), "md": (640, 400), "sm": (380, 240), "xs": (180, 180)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--options", default="{}")
    ap.add_argument("--sizes", default="lg,md,sm,xs")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--locale", default="de")
    ap.add_argument("--theme", default="light")
    ap.add_argument("--style", default="standard")
    ap.add_argument("--out", default="preview/tesserae")
    args = ap.parse_args()

    env = {k: os.environ.get(k, "") for k in ("TESSERAE_URL", "TESSERAE_MCP_TOKEN")}
    if not env["TESSERAE_URL"] or not env["TESSERAE_MCP_TOKEN"]:
        env.update(from_mcp_process())
    if not env["TESSERAE_URL"] or not env["TESSERAE_MCP_TOKEN"]:
        print("No Tesserae address or token.", file=sys.stderr)
        return 2

    out = Path(__file__).resolve().parent.parent / args.out
    out.mkdir(parents=True, exist_ok=True)
    failed = 0
    for size in args.sizes.split(","):
        w, h = SIZES[size]
        query = urllib.parse.urlencode({
            "w": w, "h": h, "options": args.options, "locale": args.locale,
            "theme": args.theme, "style": args.style, **({"sample": "1"} if args.sample else {}),
        })
        request = urllib.request.Request(
            f"{env['TESSERAE_URL'].rstrip('/')}/api/mcp/widgets/{WIDGET_ID}/render.png?{query}",
            headers={"Authorization": f"Bearer {env['TESSERAE_MCP_TOKEN']}"},
        )
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                body = response.read()
        except urllib.error.HTTPError as err:
            print(f"{size}: HTTP {err.code} {err.read().decode('utf-8', 'replace')[:300]}")
            failed += 1
            continue
        except OSError as err:
            print(f"{size}: could not reach Tesserae ({type(err).__name__})")
            failed += 1
            continue
        tag = json.loads(args.options).get("mode", "recent") if args.options.startswith("{") else "x"
        dest = out / f"{tag}-{size}.png"
        dest.write_bytes(body)
        print(f"{dest}: {len(body) / 1024:.1f} KB")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
