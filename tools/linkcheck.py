#!/usr/bin/env python3
"""List red links: [[Target]] in pages/ that match no page or redirect file. usage: linkcheck.py"""
import re
from collections import Counter
from pathlib import Path

PAGES = Path(__file__).resolve().parent.parent / "pages"


def title(f):
    rel = f.relative_to(PAGES)
    name = rel.stem.replace("%2F", "/").replace("%3A", ":").replace("_", " ")
    return f"{rel.parent.as_posix()}:{name}" if rel.parent != Path(".") else name


titles = {title(f).lower() for f in PAGES.rglob("*.wiki")}
red = Counter()
where = {}
for f in PAGES.rglob("*.wiki"):
    for m in re.finditer(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]", f.read_text()):
        t = m.group(1).strip().replace("_", " ")
        if t.startswith((":Category:", "Category:", "File:", "mcw:", ":")) or not t:
            continue
        t = t[0].upper() + t[1:]
        if t.lower() not in titles:
            red[t] += 1
            where.setdefault(t, f.stem)
for t, n in red.most_common():
    print(f"{n:4} {t}  ({where[t]})")
