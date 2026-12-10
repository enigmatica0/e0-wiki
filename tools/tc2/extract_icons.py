#!/usr/bin/env python3
"""Cut every Thaumcraft 2 item icon out of the mod's sprite sheets.

The icon of an item is found the way the game finds it: the base index from the item's
setIconCoord(x, y) call in Config.java, passed through the class's getIconFromDamage(i),
looked up in the sheet named by getTextureFile(). Block items whose inventory icon is a 3D
render (apparatus, logs, ores...) are skipped here; tools/tc2/render_blocks.py draws those.

usage: TC_SRC=<port source root> extract_icons.py <thaumcraft zip dir> <out dir>
  writes <out dir>/<Display Name>.png (64x64, nearest-neighbour; ":" -> "-") and icons.json
requires Pillow
"""
import json
import re
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tcnames as T  # noqa: E402

RES = Path(sys.argv[1]) / "thaumcraft/resources"
OUT = Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
SHEETS = {n: Image.open(RES / f"{n}.png").convert("RGBA") for n in ("items", "blocks")}
SCALE = 4


def fname(name):
    """Wiki file name: MediaWiki does not allow ':' or '/' in file names."""
    return name.replace(":", "-").replace("/", "-") + ".png"


def method(src, name):
    m = re.search(r"public \w+ " + name + r"\([^)]*\)\s*\{(.*?)\n   \}", src, re.S)
    return m.group(1) if m else None


def java_expr(e):
    """Tiny Java int expression -> Python: ternaries, this.iconIndex, i."""
    e = e.strip().rstrip(";").replace("this.iconIndex", "base")
    inner = re.compile(r"\(([^()?]+)\?([^():]+):([^()]+)\)")  # parenthesised ternary
    while inner.search(e):
        e = inner.sub(r"((\2) if (\1) else (\3))", e)
    m = re.fullmatch(r"([^?]+)\?([^:]+):(.+)", e)  # top-level ternary
    if m:
        e = f"(({m.group(2)}) if ({m.group(1)}) else ({m.group(3)}))"
    return e


def icon_fn(cls):
    """Return f(base, meta) for the class (following extends), or None if unsupported."""
    src = T.class_file(cls)
    while src:
        body = method(src, "getIconFromDamage")
        if body is not None:
            rets = re.findall(r"return (.+?);", body)
            if len(rets) == 1 and "ThaumCraftApi" not in body:
                expr = java_expr(rets[0])
                return lambda base, i, expr=expr: int(eval(expr, {}, {"base": base, "i": i}))
            if "getProjectCategory" in body:  # Discovery: icon by research category
                return lambda base, i: base
            return None
        parent = re.search(r"class \w+ extends (\w+)", src)
        src = T.class_file(parent.group(1)) if parent else ""
    return lambda base, i: base  # Item default


def sheet_of(cls):
    src = T.class_file(cls)
    while src:
        body = method(src, "getTextureFile")
        if body:
            m = re.search(r'"/thaumcraft/resources/(items|blocks)\.png"', body)
            if m:
                return m.group(1)
        parent = re.search(r"class \w+ extends (\w+)", src)
        src = T.class_file(parent.group(1)) if parent else ""
    return "items"


ICON_COORD = {}
for fld, body in re.findall(r"mod_ThaumCraft\.(\w+) = new \w+\((.*?)\);", T.CONFIG, re.S):
    m = re.search(r"setIconCoord\((\d+), (\d+)\)", body)
    if m:
        ICON_COORD[fld] = int(m.group(2)) * 16 + int(m.group(1))
FLAT_BLOCK_ITEMS = {"blockCustomPlants"}  # plants are drawn flat in the inventory
BLOCK_ITEMS = {fld: ib for fld, ib in re.findall(r"registerBlock\(mod_ThaumCraft\.(\w+), (\w+)\.class\)", T.CONFIG)}

manifest, skipped = {}, []
for fld, cls in T.FIELD_CLASS.items():
    if not (fld.startswith("item") or fld in BLOCK_ITEMS):
        continue
    if fld.startswith("block"):
        if fld not in FLAT_BLOCK_ITEMS:
            skipped.append(fld)  # cube or modelled block: drawn by render_blocks.py
            continue
        cls = BLOCK_ITEMS[fld]
    fn = icon_fn(cls)
    if fn is None:
        skipped.append(fld)
        continue
    names = T.meta_names(T.class_file(T.FIELD_CLASS.get(fld, cls))) or T.meta_names(T.class_file(cls))
    metas = sorted(names) if names else [0]
    base = ICON_COORD.get(fld, 0)
    sheet = sheet_of(cls)
    for meta in metas:
        name = T.tc_name(fld, meta)
        if not name or name.startswith(("item", "block", "tcb")) or name.endswith(": "):
            continue
        idx = fn(base, meta)
        if name in manifest:
            continue
        x, y = idx % 16 * 16, idx // 16 * 16
        tile = SHEETS[sheet].crop((x, y, x + 16, y + 16)).resize((16 * SCALE, 16 * SCALE), Image.NEAREST)
        tile.save(OUT / fname(name))
        manifest[name] = {"field": fld, "meta": meta, "sheet": sheet, "index": idx}

# Discovery / Theory: one icon per research category (iconIndex + category*16 for Discovery)
for fld, label in (("itemDiscovery", "Discovery"), ("itemTheory", "Theory")):
    base = ICON_COORD.get(fld)
    if base is None:
        continue
    for cat, cname in enumerate(["Lost", "Forbidden", "Tainted", "Eldritch"]):
        idx = base + cat * 16
        x, y = idx % 16 * 16, idx // 16 * 16
        name = f"{label} ({cname})"
        SHEETS["items"].crop((x, y, x + 16, y + 16)).resize((64, 64), Image.NEAREST).save(OUT / fname(name))
        manifest[name] = {"field": fld, "category": cat, "sheet": "items", "index": idx}

json.dump(manifest, open(OUT / "icons.json", "w"), indent=1)
print(f"{len(manifest)} icons; skipped (3D or unsupported): {skipped}", file=sys.stderr)
