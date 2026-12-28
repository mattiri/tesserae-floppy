"""Build the zip for **Widgets, Upload widget** in Tesserae.

The widget is installed under the name of its folder. The archive therefore
holds one folder, ``floppy_media/``, with the widget's files in it and
nothing else (no tests, tools, docs or screenshots):

    python3 tools/build_zip.py          # writes floppy_media.zip beside this folder

A release for the community catalog is something else: it is the source
archive of a tagged version of this repository, with ``plugin.json`` at its
root. See docs/pull-request.md.
"""

from __future__ import annotations

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "floppy_media"
FILES = ["plugin.json", "server.py", "client.js"]


def build(out: Path | None = None) -> Path:
    out = out or ROOT / f"{NAME}.zip"
    files = [ROOT / name for name in FILES] + sorted((ROOT / "strings").glob("*.json"))
    missing = [str(f) for f in files if not f.is_file()]
    if missing:
        raise SystemExit(f"missing: {', '.join(missing)}")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            archive.write(path, Path(NAME) / path.relative_to(ROOT))
    return out


if __name__ == "__main__":
    print(build())
