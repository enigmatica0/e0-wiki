#!/usr/bin/env python3
"""Structures for TC2Viewer.structure (tools/tc2/widget/tc2-viewer.js) from Enigmatica Zero's E0Struct definitions.

usage: gen_structures.py [<e0struct config dir>]
  default: ../enigmatica-zero/pack/overrides/config/e0struct next to this checkout

Writes tools/tc2/widget/data/structures.json and pages/MediaWiki/Structures.json.wiki (the same JSON, for the wiki), and
tools/tc2/widget/data/models.json (all block models, as MediaWiki:BlockModels.json); copies tools/tc2/widget/tc2-viewer.js to
pages/MediaWiki/TC2Viewer.js.wiki. Run it after changing the widget, models or E0Struct definitions. Each
key character becomes the block models it accepts (names in tools/tc2/models/*.json), with the item names shown for them
and a note for orientation rules. Unknown rules stop with an error, so a new block needs an entry below.
"""
import json, os, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import tcnames  # noqa: E402  (TC_SRC: the port's source, for block localizations)

SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "enigmatica-zero" / "pack" / "overrides" / "config" / "e0struct"
E0SRC = SRC.parents[3] / "src" / "struct" / "net" / "minecraft" / "src" / "E0StructPortBlock.java"

VANILLA_BLOCKS = {"tile.glass": "Glass", "tile.wood": "Oak Wood Planks", "tile.stone": "Stone", "tile.blockIron": "Block of Iron",
                  "tile.blockFenceIron": "Iron Fence",   # IndustrialCraft 2
                  "tile.stonebricksmooth": "Stone Bricks", "tile.tcbthaumium": "Block of Thaumium",
                  "tile.tcbappstone@5": "Eldritch Stone"}
ORES = {"blockCopper": "Copper Block"}   # IC2's, under the ore name E0Struct gives it
# tile entity classes -> the block that has them, and its model for each axis the rule asks for
TILES = {"thaumcraft.machine.TilePurifier": ("Vis Purifier", {"Y": "Vis Purifier (vertical)", "Z": "Vis Purifier"})}
MODELS = {}
for f in sorted((ROOT / "tools/tc2/models").glob("*.json")):
    MODELS.update(json.load(open(f)))


def read_json(p):
    text = "\n".join(l for l in open(p, encoding="utf-8").read().split("\n") if not l.lstrip().startswith("//"))
    return json.loads(text)


def ports():
    src = E0SRC.read_text()
    types = re.findall(r'"([^"]+)"', re.search(r"TYPES = \{([^}]*)\}", src).group(1))
    names = re.findall(r'"([^"]+)"', re.search(r"NAMES = \{([^}]*)\}", src).group(1))
    return dict(zip(types, names))


PORTS = ports()


def block_names(name, meta):
    """Display names of a block by unlocalized name (meta None: every meta that has a name)."""
    if f"{name}@{meta}" in VANILLA_BLOCKS:
        return [VANILLA_BLOCKS[f"{name}@{meta}"]]
    if name in VANILLA_BLOCKS:
        return [VANILLA_BLOCKS[name]]
    if meta is not None:
        n = tcnames.LOCAL.get(f"{name}.{meta}.name") or tcnames.LOCAL.get(f"{name}.name")
        return [n] if n else []
    found = sorted((int(k[len(name) + 1:-5]), v) for k, v in tcnames.LOCAL.items()
                   if k.startswith(name + ".") and k[len(name) + 1:-5].isdigit())
    return [v for _, v in found]


def resolve(rule):
    """-> (models, items, note)"""
    if isinstance(rule, dict) and rule.get("preview") == "first":   # shown as its first block; the rest in the note
        models, items, note = resolve({k: v for k, v in rule.items() if k != "preview"})
        rest = [i for i in dict.fromkeys(items[1:]) if i != items[0]]
        return models[:1], items[:1], note or ("Any of these may instead be: " + ", ".join(rest) if rest else None)
    if rule == "air":
        return [], [], None
    if "any" in rule:
        models, items, notes = [], [], []
        for r in rule["any"]:
            m, i, n = resolve(r)
            models += m
            items += i
            if n:
                notes.append(n)
        return models, items, notes[0] if notes else None
    if "block" in rule:
        names = block_names(rule["block"], rule.get("meta"))
        models, items = names, names
    elif "ore" in rule:
        models = items = [ORES[rule["ore"]]]
    elif "spawner" in rule:
        models = items = ["Monster Spawner"]
    elif "port" in rule:
        models = items = [PORTS[rule["port"]]]
    elif "tile" in rule:
        item, by_axis = TILES[rule["tile"]]
        axis = {"up": "Y", "down": "Y", "north": "Z", "south": "Z", "east": "X", "west": "X"}.get(rule.get("axis") or rule.get("facing"), "Z")
        models, items = [by_axis.get(axis, item)], [item]
    else:
        sys.exit(f"gen_structures: unknown rule {rule}")
    missing = [m for m in models if m not in MODELS]
    if missing or not models:
        sys.exit(f"gen_structures: no model for {missing or rule} (add one to tools/tc2/models/*.json)")
    note = None
    if "spawner" in rule:
        note = "Spawns " + rule["spawner"] + "s (as in a dungeon)"
    if "axis" in rule:
        note = "Lies along the machine"
    elif "facing" in rule:
        note = "Faces the machine's " + rule["facing"]
    return models, items, note


def main():
    machines = {}
    for f in sorted((SRC / "machines").glob("*.json")):
        m = read_json(f)
        machines[m["structure"]] = m
    out = {}
    for f in sorted((SRC / "structures").glob("*.json")):
        s = read_json(f)
        key = {}
        for ch, rule in s["key"].items():
            models, items, note = resolve(rule)
            entry = {"blocks": models}
            if items != models:
                entry["items"] = items
            if note:
                entry["note"] = note
            key[ch] = entry
        layers = []
        for l in s["layers"]:
            layer = {"rows": l["rows"]}
            if "repeat" in l:
                layer["repeat"] = l["repeat"]
            layers.append(layer)
        m = machines.get(s["id"], {})
        d = {"name": m.get("name", s.get("name", s["id"])), "layers": layers, "key": key}
        if s.get("uniform"):
            d["uniform"] = s["uniform"]
        if m.get("research"):
            d["research"] = m["research"]
        out[s["id"]] = d
    text = json.dumps(out, indent=1, ensure_ascii=False)
    (ROOT / "tools/tc2/widget" / "data").mkdir(parents=True, exist_ok=True)
    (ROOT / "tools/tc2/widget" / "data" / "structures.json").write_text(text + "\n")
    (ROOT / "pages" / "MediaWiki" / "Structures.json.wiki").write_text(text + "\n")
    # the wiki runs the same viewer file (Common.js loads MediaWiki:TC2Viewer.js)
    (ROOT / "pages" / "MediaWiki" / "TC2Viewer.js.wiki").write_text((ROOT / "tools/tc2/widget" / "tc2-viewer.js").read_text())
    # the block models too, so tools/tc2/widget/ works on its own (the wiki reads MediaWiki:BlockModels.json)
    (ROOT / "tools/tc2/widget" / "data" / "models.json").write_text(json.dumps(MODELS, separators=(",", ":")) + "\n")
    print(f"structures: {', '.join(out)}", file=sys.stderr)


main()
