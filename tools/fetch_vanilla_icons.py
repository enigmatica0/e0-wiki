#!/usr/bin/env python3
"""Download inventory icons for vanilla items used in recipes from minecraft.wiki (Invicon_*.png).

Saved as files/MC <name>.png, scaled to 64x64 with nearest-neighbour. These are current
Minecraft textures, not the 1.2.5 ones. usage: fetch_vanilla_icons.py recipes.json  (needs Pillow)
"""
import io
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

FILES = Path(__file__).resolve().parent.parent / "files"
# 1.2.5 name -> current wiki name, where they differ
RENAME = {"Wood": "Oak Log", "Oak Wood": "Oak Log", "Spruce Wood": "Spruce Log", "Birch Wood": "Birch Log",
          "Jungle Wood": "Jungle Log", "Wooden Planks": "Oak Planks", "Rose": "Poppy", "Rose Red": "Red Dye",
          "Cactus Green": "Green Dye", "Dandelion Yellow": "Yellow Dye", "Stone Slab": "Smooth Stone Slab",
          "Moss Stone": "Mossy Cobblestone", "Raw Fish": "Raw Cod", "Cooked Fish": "Cooked Cod",
          "Leaves": "Oak Leaves", "Sapling": "Oak Sapling", "Seeds": "Wheat Seeds", "Melon": "Melon Slice",
          "Nether Brick": "Nether Bricks", "Wool": "White Wool", "Tall Grass": "Short Grass",
          "Water Bottle": "Water Bottle", "Lapis Lazuli Ore": "Lapis Lazuli Ore"}
for n in ("13", "cat", "blocks", "chirp", "far", "mall", "mellohi", "stal", "strad", "ward", "11"):
    RENAME[f"Music Disc ({n})"] = f"Music Disc {n.capitalize() if not n.isdigit() else n}"

names = json.load(open(sys.argv[1]))["vanilla_names"]
missing = []
for n in names:
    out = FILES / f"MC {n}.png"
    if out.exists():
        continue
    wiki = RENAME.get(n, n).replace(" ", "_")
    url = "https://minecraft.wiki/w/Special:FilePath/" + urllib.parse.quote(f"Invicon_{wiki}.png")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "tc2-wiki-image-fetch/1"})
        data = urllib.request.urlopen(req, timeout=30).read()
        im = Image.open(io.BytesIO(data)).convert("RGBA")
        if im.size[0] < 64:
            im = im.resize((64, 64 * im.size[1] // im.size[0]), Image.NEAREST)
        im.save(out)
    except Exception as e:  # noqa: BLE001
        missing.append(f"{n} ({e})")
    time.sleep(0.3)
print(f"missing: {missing}", file=sys.stderr)
