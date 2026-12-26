"""Embed locales/*.json into desktop/plugin.js.

The desktop app loads only plugin.js, so the translations travel inside it. The JSON files are the
source; run this after editing them:

    python scripts/sync_locales.py          # rewrite plugin.js
    python scripts/sync_locales.py --check  # exit 1 if plugin.js is out of date
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLUGIN_JS = ROOT / "desktop" / "plugin.js"
MARKER = re.compile(r"/\* LOCALES:BEGIN \*/.*?/\* LOCALES:END \*/", re.S)


def bundle() -> dict:
    out = {}
    for path in sorted((ROOT / "locales").glob("*.json")):
        out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
    return out


def render() -> str:
    data = json.dumps(bundle(), ensure_ascii=False, indent=2, sort_keys=True)
    return "/* LOCALES:BEGIN */" + data + "/* LOCALES:END */"


def embedded(text: str) -> dict:
    match = MARKER.search(text)
    if not match:
        raise SystemExit("LOCALES markers not found in plugin.js")
    raw = match.group(0)[len("/* LOCALES:BEGIN */"):-len("/* LOCALES:END */")]
    return json.loads(raw)


def main(argv: list[str]) -> int:
    text = PLUGIN_JS.read_text(encoding="utf-8")
    if "--check" in argv:
        if embedded(text) != bundle():
            print("plugin.js locales are out of date: run scripts/sync_locales.py")
            return 1
        print("plugin.js locales are up to date")
        return 0
    if not MARKER.search(text):
        raise SystemExit("LOCALES markers not found in plugin.js")
    new = MARKER.sub(lambda _m: render(), text, count=1)
    PLUGIN_JS.write_text(new, encoding="utf-8", newline="\n")
    print("plugin.js locales updated")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
