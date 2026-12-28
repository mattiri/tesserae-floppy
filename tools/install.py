"""Install the widget into Tesserae over its MCP interface.

Builds a gzipped tarball in memory (root: ``floppy_media/``, the same files
as ``tools/build_zip.py``) and posts it to ``POST /api/mcp/widgets/install``,
which installs or replaces a widget of the same id and reloads the registry.

The server's address and token are never printed or stored here. They come
from the environment (``TESSERAE_URL`` and ``TESSERAE_MCP_TOKEN``) or, when
they are not set, from the environment of the running ``tesserae-mcp``
process, which is where the desktop app keeps them.

Usage:  python3 tools/install.py [--dry-run]
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDGET_ID = "floppy_media"
FILES = ("plugin.json", "server.py", "client.js")


def from_mcp_process() -> dict[str, str]:
    """TESSERAE_* variables from the running tesserae-mcp, by name only."""
    out = subprocess.run(["pgrep", "-f", "tesserae-mcp"], capture_output=True, text=True).stdout
    found: dict[str, str] = {}
    for pid in out.split():
        line = subprocess.run(["ps", "eww", "-p", pid, "-o", "command="], capture_output=True, text=True).stdout
        for item in line.split():
            key, _, value = item.partition("=")
            if key in ("TESSERAE_URL", "TESSERAE_MCP_TOKEN") and value:
                found[key] = value
        if len(found) == 2:
            break
    return found


def tarball() -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        for name in FILES:
            archive.add(ROOT / name, f"{WIDGET_ID}/{name}")
        for path in sorted((ROOT / "strings").glob("*.json")):
            archive.add(path, f"{WIDGET_ID}/strings/{path.name}")
    return buf.getvalue()


def main() -> int:
    dry = "--dry-run" in sys.argv
    env = {k: os.environ.get(k, "") for k in ("TESSERAE_URL", "TESSERAE_MCP_TOKEN")}
    if not env["TESSERAE_URL"] or not env["TESSERAE_MCP_TOKEN"]:
        env.update(from_mcp_process())
    data = tarball()
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    print(f"{WIDGET_ID} {manifest['version']}: {len(data)} bytes, {len(FILES) + len(list((ROOT / 'strings').glob('*.json')))} files")
    if dry:
        return 0
    if not env["TESSERAE_URL"] or not env["TESSERAE_MCP_TOKEN"]:
        print("No Tesserae address or token: neither in this environment nor in a running tesserae-mcp.", file=sys.stderr)
        return 2

    request = urllib.request.Request(
        f"{env['TESSERAE_URL'].rstrip('/')}/api/mcp/widgets/install",
        data=data, method="POST",
        headers={"Authorization": f"Bearer {env['TESSERAE_MCP_TOKEN']}", "Content-Type": "application/gzip"},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        print(f"HTTP {err.code}: {err.read().decode('utf-8', 'replace')[:400]}", file=sys.stderr)
        return 1
    except OSError as err:
        # The message may contain the address; keep it out of the output.
        print(f"Could not reach Tesserae ({type(err).__name__}).", file=sys.stderr)
        return 1
    print(json.dumps(body, indent=2))
    return 0 if body.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
