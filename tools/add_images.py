#!/usr/bin/env python3
"""Set `| image = ...` in each page's {{Infobox}} from files/ (icons and block renders).

A page gets the file named after its title; a page that groups several items (the target of
redirects, e.g. Runic Essence) gets the first redirecting item's file. Pages that already set
an image keep it. usage: add_images.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES, FILES = ROOT / "pages", ROOT / "files"


def title(f):
    return f.stem.replace("%2F", "/").replace("%3A", ":").replace("_", " ")


def fname(t):
    return t.replace(":", "-").replace("/", "-") + ".png"


redirect_sources = {}
for f in sorted(PAGES.glob("*.wiki")):
    m = re.match(r"#REDIRECT \[\[([^\]#|]+)", f.read_text())
    if m:
        redirect_sources.setdefault(m.group(1).strip(), []).append(title(f))
n = 0
for f in sorted(PAGES.glob("*.wiki")):
    text = f.read_text()
    if "{{Infobox" not in text or text.startswith("#REDIRECT"):
        continue
    t = title(f)
    cands = [t] + sorted(redirect_sources.get(t, []))
    img = next((fname(c) for c in cands if (FILES / fname(c)).exists()), None)
    if not img:
        continue
    m = re.search(r"\{\{Infobox[^\n]*\n", text)
    box_end = text.index("}}", m.start())
    box = text[m.start():box_end]
    if re.search(r"^\|\s*image\s*=\s*\S", box, re.M):
        continue
    box2 = re.sub(r"^\|\s*image\s*=\s*\n", "", box, flags=re.M)
    box2 = box2.replace(m.group(0), m.group(0) + f"| image      = {img}\n", 1)
    f.write_text(text[:m.start()] + box2 + text[box_end:])
    n += 1
print(f"infobox images set on {n} pages")
