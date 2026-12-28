"""Take the screenshots for the community catalog.

Each one is the widget at 1200 x 800, drawn by ``tools/preview.py`` from the
invented Floppy of ``tests/test_server.py`` (``--standin``), so no real
library, name or cover is in them. English, the standard look.

    <python of a Tesserae checkout> tools/screenshots.py

The files go to ``docs/screenshots/``: ``lg.png`` is the picture the catalog
shows on its Browse page, ``extra-1.png`` to ``extra-4.png`` the carousel
after it. Pillow is needed for the covers, hence the interpreter of a
Tesserae checkout, which brings it along.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
SIZE = "1200x800"

SHOTS = {
    "lg.png": {"mode": "recent", "count": 6},
    "extra-1.png": {"mode": "shuffle", "count": 6},
    "extra-2.png": {"mode": "pick", "library_media": ["tv", "movie"]},
    "extra-3.png": {"mode": "shuffle", "count": 6, "layout": "grid", "covers_only": True},
    "extra-4.png": {"mode": "top", "range": "year", "count": 6},
}


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, options in SHOTS.items():
        dest = OUT / name
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "preview.py"), "--standin", "--solo",
             "--locale", "en", "--cells", SIZE, "--options", json.dumps(options),
             "--out", str(dest)],
            capture_output=True, text=True,
        )
        print(result.stdout.strip() or result.stderr.strip()[-300:])
        if result.returncode or not dest.is_file():
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
