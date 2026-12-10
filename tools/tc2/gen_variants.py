#!/usr/bin/env python3
"""Add a generated "Variants" table (icon, name, metadata) to pages that cover several items.

A page's variants are the page itself plus every redirect pointing to it (e.g. "Runic Essence:
Air" -> Runic Essence), and "<Page> (...)" icons (Discovery (Lost), ...). Only items with an
image in files/ are listed; pages with fewer than two are skipped, as are pages that already
show every variant's icon. The table goes after the lead, between
<!-- generated:variants begin/end --> markers. usage: gen_variants.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGES, FILES = ROOT / "pages", ROOT / "files"
ICONS = json.load(open(ROOT / "tools/tc2/data/icons.json"))
BEGIN, END = "<!-- generated:variants begin -->", "<!-- generated:variants end -->"


def title(f):
    return f.stem.replace("%2F", "/").replace("%3A", ":").replace("_", " ")


def fname(t):
    return t.replace(":", "-").replace("/", "-") + ".png"


redirects = {}
for f in PAGES.glob("*.wiki"):
    m = re.match(r"#REDIRECT \[\[([^\]#|]+)", f.read_text())
    if m:
        redirects.setdefault(m.group(1).strip(), []).append(title(f))
stems = {p.stem for p in FILES.glob("*.png")}
n = 0
for f in sorted(PAGES.glob("*.wiki")):
    text = f.read_text()
    if text.startswith("#REDIRECT") or f.parent != PAGES:
        continue
    t = title(f)
    names = [t] + sorted(redirects.get(t, []))
    names += sorted(s for s in stems if s.startswith(t + " (") and s not in names)
    vs = [v for v in dict.fromkeys(names) if fname(v)[:-4] in stems]
    body = re.sub(re.escape(BEGIN) + ".*?" + re.escape(END) + "\n*", "", text, flags=re.S)
    if len(vs) < 2 or all(f"File:{fname(v)}" in body for v in vs):
        if body != text:
            f.write_text(body)
        continue
    meta = {v: ICONS.get(v, {}).get("meta") for v in vs}
    rows = ['{| class="wikitable"', "! Icon !! Name" + (" !! Metadata" if any(m is not None for m in meta.values()) else "")]
    for v in sorted(vs, key=lambda v: (meta[v] is None, meta[v] or 0, v)):
        page = PAGES / (v.replace(" ", "_").replace(":", "%3A").replace("/", "%2F") + ".wiki")
        is_page = v != t and page.exists()
        link = v if is_page else ""
        label = f"[[{v}]]" if is_page else (f"'''{v}'''" if v == t else v)
        cells = [f"[[File:{fname(v)}|32px|link={link}|{v}]]", label]
        if any(m is not None for m in meta.values()):
            cells.append("" if meta[v] is None else str(meta[v]))
        rows.append("|-\n| " + " || ".join(cells))
    rows.append("|}")
    block = f"{BEGIN}\n== Variants ==\n" + "\n".join(rows) + f"\n{END}\n\n"
    m = re.search(r"^==[^=]", body, re.M)
    pos = m.start() if m else len(body)
    f.write_text(body[:pos] + block + body[pos:])
    n += 1
print(f"variant tables on {n} pages")
