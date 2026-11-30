#!/usr/bin/env python3
"""Fix Markdown leftovers in wikitext: '- item' lists, **bold**, '## heading', `code`. usage: lint.py [--check]"""
import re
import sys
from pathlib import Path

PAGES = Path(__file__).resolve().parent.parent / "pages"
check = "--check" in sys.argv
bad = 0
for f in PAGES.rglob("*.wiki"):
    s = f.read_text()
    t = re.sub(r"^- ", "* ", s, flags=re.M)
    t = re.sub(r"^  - ", "** ", t, flags=re.M)
    t = re.sub(r"\*\*([^*\n]+)\*\*", r"'''\1'''", t)
    t = re.sub(r"^(#{2,6}) (.+?) *#*$", lambda m: "=" * len(m.group(1)) + f" {m.group(2).strip('= ')} " + "=" * len(m.group(1)), t, flags=re.M)
    t = re.sub(r"(?<![`<])`([^`\n]+)`", r"<code>\1</code>", t)
    if t != s:
        bad += 1
        print(f.name)
        if not check:
            f.write_text(t)
sys.exit(1 if check and bad else 0)
