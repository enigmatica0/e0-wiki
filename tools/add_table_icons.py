#!/usr/bin/env python3
"""Put the icon in front of table cells that name an item, e.g. variant tables.

A cell whose whole content is an item name (plain, '''bold''', [[link]] or [[link|label]]) with a
file in files/ gets "[[File:<name>.png|32px|link=<target>]] " prepended. Cells that already
contain a file, and generated recipe blocks, are left alone. usage: add_table_icons.py
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = {f.stem: f.name for f in (ROOT / "files").glob("*.png") if not f.name.startswith(("TC2 ", "MC "))}
CELL = re.compile(r"^(\s*)(?:'''|\[\[)?([^\[\]|']+?)(?:'''|\]\]|\|[^\]]*\]\])?(\s*)$")


def iconize(cell):
    if "File:" in cell or "{{" in cell:
        return cell
    m = CELL.match(cell)
    if not m:
        return cell
    name = m.group(2).strip()
    fn = FILES.get(name.replace(":", "-").replace("/", "-"))
    if not fn:
        return cell
    link = name if "[[" in cell else ""
    return f"{m.group(1)}[[File:{fn}|32px|link={link}|{name}]] {cell.strip()}{m.group(3)}"


n = 0
GENERATED = {"Crafting_recipes", "Infusion_recipes", "Item_vis_values", "List_of_research"}  # gen_recipes.py
for f in sorted((ROOT / "pages").glob("*.wiki")):
    if f.stem in GENERATED:
        continue
    text = f.read_text()
    out, gen = [], False
    for line in text.split("\n"):
        if "<!-- generated:recipes" in line:
            gen = "begin" in line
        if not gen and line.startswith("|") and not line.startswith(("|-", "|}", "|+")) and "=" not in line.split("||")[0][:3]:
            body = line[1:]
            if "||" in body or body.strip():
                cells = body.split("||")
                new = "||".join(iconize(c) for c in cells)
                if new != body:
                    line = "|" + new
                    n += 1
        out.append(line)
    new = "\n".join(out)
    if new != text:
        f.write_text(new)
print(f"icons added to {n} table rows")
