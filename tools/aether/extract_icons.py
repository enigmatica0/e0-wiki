#!/usr/bin/env python3
"""Cut Aether block and item icons from the mod's texture sheets into files/<Display name>.png.

The table below was written from the released aether-mp-port code (AetherBlocks.java, AetherItems.java and the
Block*/Item* classes): for each in-game display name, the sheet, the 16x16 tile index the game uses for the inventory
icon (getBlockTextureFromSideAndMetadata / getIconFromDamage / setIconIndex) and the colour it multiplies the icon by
(getRenderColor / getColorFromDamage). Blocks are shown as one flat face (the side face of cubes). Sheets:
  B = /aetherBlocks.png, I = /aetherItems.png (Aether zip, Jar/),
  T = /terrain.png, V = /gui/items.png (vanilla 1.2.5 client jar; Zanite Block, Enchanted Gravitite, Chest Mimic and the
      ItemColouredArmor pieces use vanilla tiles, tinted),
  E = /aether/e0items.png, EB = /aether/e0blocks.png (Enigmatica Zero's own sheets, aether-mp-port res/aether/; --port-res),
  C = /e0compass/items.png (E0Compass, enigmatica-zero src/compass/res/e0compass/; --compass-res).
Icons are scaled to 64x64 nearest-neighbour, like the "MC *.png" icons. Existing files that are not on this list are
never overwritten; a name that already exists is skipped unless --force is given.

usage: extract_icons.py [--force] [--zip AETHER_ZIP] [--jar MC_CLIENT_JAR] [--port-res DIR] [--compass-res DIR] [--out FILES_DIR]
  defaults: ~/e0/sources/cache/Aether_v1.9_Pre-release_3_Minecraft_1.2.5.zip,
            ~/e0/sources/cache/minecraft-1.2.5-client.jar, ~/e0/aether-mp-port/res,
            ~/e0/enigmatica-zero/src/compass/res, <repo>/files
  (the E0 sheets must be from a checkout that has the items, e.g. aether-mp-port e0/integ)
Needs Pillow (e.g. `uv run --with pillow python tools/aether/extract_icons.py`).
"""
import argparse
import io
import zipfile
from pathlib import Path

from PIL import Image

REPO = Path(__file__).resolve().parents[2]
CACHE = Path.home() / "e0" / "sources" / "cache"
SHEETS = {"B": ("aether", "Jar/aetherBlocks.png"), "I": ("aether", "Jar/aetherItems.png"),
          "T": ("mc", "terrain.png"), "V": ("mc", "gui/items.png"),
          "E": ("port", "aether/e0items.png"), "EB": ("port", "aether/e0blocks.png"), "C": ("compass", "e0compass/items.png")}

# name: (sheet, index[, tint 0xRRGGBB])
BLOCKS = {
    "Aether Portal": ("B", 35),
    "Aether Dirt": ("B", 6),
    "Aether Grass": ("B", 15),
    "Enchanted Aether Grass": ("B", 52),
    "Quicksoil": ("B", 37),
    "Quicksoil Glass": ("B", 38),
    "Holystone": ("B", 19),
    "Mossy Holystone": ("B", 30),
    "Holystone Bricks": ("B", 59),
    "Holystone Stairs": ("B", 19),
    "Mossy Holystone Stairs": ("B", 30),
    "Holystone Fence": ("B", 19),
    "Mossy Holystone Fence": ("B", 30),
    "Icestone": ("B", 20),
    "Icestone Stairs": ("B", 20),
    "Icestone Fence": ("B", 20),
    "Cold Aercloud": ("B", 0),
    "Blue Aercloud": ("B", 0, 11206655),
    "Gold Aercloud": ("B", 0, 16777088),
    "Aerogel": ("B", 1),
    "Skyroot Log": ("B", 40),
    "Golden Oak Log": ("B", 11),
    "Skyroot Plank": ("B", 34),
    "Skyroot Stairs": ("B", 34),
    "Skyroot Fence": ("B", 34),
    "Skyroot Leaves": ("B", 39),
    "Golden Oak Leaves": ("B", 12),
    "Skyroot Sapling": ("B", 42),
    "Golden Oak Sapling": ("B", 13),
    "Ambrosium Ore": ("B", 2),
    "Ambrosium Torch": ("B", 3),
    "Zanite Ore": ("B", 44),
    "Zanite Block": ("T", 22, 10066431),          # Block.blockSteel's tile, tinted
    "Gravitite Ore": ("B", 17),
    "Enchanted Gravitite": ("T", 22, 16755455),   # Block.blockSteel's tile, tinted
    "Altar": ("B", 7),                             # the Enchanter (side)
    "Freezer": ("B", 9),
    "Incubator": ("B", 21),
    "Carved Trap": ("B", 5),
    "Angelic Trap": ("B", 4),
    "Hellfire Trap": ("B", 18),
    "Chest Mimic": ("T", 27),                      # vanilla chest front
    "Treasure Chest": ("B", 28),
    "Carved Stone": ("B", 5),
    "Angelic Stone": ("B", 4),
    "Hellfire Stone": ("B", 18),
    "Sentry Stone": ("B", 26),
    "Light Angelic Stone": ("B", 25),
    "Light Hellfire Stone": ("B", 27),
    "Locked Carved Stone": ("B", 5),
    "Locked Angelic Stone": ("B", 4),
    "Locked Hellfire Stone": ("B", 18),
    "Locked Sentry Stone": ("B", 26),
    "Locked Light Angelic Stone": ("B", 25),
    "Locked Light Hellfire Stone": ("B", 27),
    "Carved Stairs": ("B", 5),
    "Angelic Stairs": ("B", 4),
    "Hellfire Stairs": ("B", 18),
    "Carved Fence": ("B", 5),
    "Angelic Fence": ("B", 4),
    "Hellfire Fence": ("B", 18),
    "Pillar": ("B", 32),
    "Pillar Top": ("B", 31),
    "Pillar Bottom": ("B", 31),                    # BlockPillar: meta != 0 -> sprTopSide
    "White Flower": ("B", 43),
    "Purple Flower": ("B", 36),
    "Berry Bush": ("B", 50),
    "Bush Stem": ("B", 49),
    "Christmas Leaves": ("B", 45),
    "Decorative Leaves": ("B", 46),
    "Crystal Leaves": ("B", 54),
    "Crystal Fruit Leaves": ("B", 56),
    "Present": ("B", 48),
    "Sun Altar": ("B", 58),
}

# Enigmatica Zero additions (AetherItems/AetherBlocks/AetherThaumcraft in aether-mp-port e0/integ; E0CompassItem)
E0 = {
    "Enchanted Blue Berry": ("E", 0),
    "Aerroot": ("E", 1),
    "Roasted Aerroot": ("E", 2),
    "Cloudcotton": ("E", 3),
    "Zanite and Steel": ("E", 8),
    "Lucky Charm": ("E", 9),
    "Scaffold Wand": ("E", 10),
    "Condensed Scaffold": ("E", 11),
    "Ambrosium Block": ("EB", 0),
    "Infused Ambrosium": ("EB", 1),
    "Zanite Cauldron": ("EB", 3),                  # side face
    "Gravitic Controller": ("EB", 9),              # the front (lens)
    "Aetheric Input Port": ("EB", 11),
    "Light Bridge": ("EB", 13),
    "Cleansing Petal": ("I", 0, 0x9FE4FF),         # the Aechor Petal, tinted (ItemCleansingPetal)
    "Scaffold Weaver": ("EB", 16),                 # side face
    "Incorporeal Scaffold": ("EB", 19),
    "Nature's Compass": ("C", 0),                  # the needle's first icon
}

RING, PENDANT, GLOVE, GLOVE_CHAIN, CAPE = 55, 42, 26, 27, 15
ITEMS = {
    "Victory Medal": ("I", 70),
    "Bronze Key": ("I", 36, -7638187 & 0xFFFFFF),
    "Silver Key": ("I", 36, -6710887 & 0xFFFFFF),
    "Gold Key": ("I", 36, -13312 & 0xFFFFFF),
    "Blue Moa Egg": ("I", 1, 7829503),
    "Black Moa Egg": ("I", 1, 2236962),
    "White Moa Egg": ("I", 1, 16777215),
    "Aechor Petal": ("I", 0),
    "Golden Amber": ("I", 28),
    "Skyroot Stick": ("I", 61),
    "Golden Dart": ("I", 19),
    "Poison Dart": ("I", 20),                      # ItemDart: damage 1 -> tile 20 (purple tip)
    "Enchanted Dart": ("I", 18),
    "Dart Shooter": ("I", 21),
    "Poison Shooter": ("I", 23),
    "Enchanted Shooter": ("I", 22),
    "Ambrosium Shard": ("I", 4),
    "Healing Stone": ("I", 33),
    "Zanite Gemstone": ("I", 71),
    "Blue Music Disk": ("I", 9),
    "Valkyrie Music Disk": ("I", 79),
    "Skyroot Bucket": ("I", 10),
    "Skyroot Water Bucket": ("I", 14),             # in game "Water Bucket" (prefixed: vanilla name)
    "Skyroot Milk Bucket": ("I", 11),              # in game "Milk Bucket" (prefixed: vanilla name)
    "Poison Bucket": ("I", 12),
    "Remedy Bucket": ("I", 13),
    "Skyroot Pickaxe": ("I", 50), "Skyroot Shovel": ("I", 59), "Skyroot Axe": ("I", 7), "Skyroot Sword": ("I", 64),
    "Holystone Pickaxe": ("I", 49), "Holystone Shovel": ("I", 58), "Holystone Axe": ("I", 6), "Holystone Sword": ("I", 63),
    "Zanite Pickaxe": ("I", 51), "Zanite Shovel": ("I", 60), "Zanite Axe": ("I", 8), "Zanite Sword": ("I", 65),
    "Gravitite Pickaxe": ("I", 48), "Gravitite Shovel": ("I", 57), "Gravitite Axe": ("I", 5), "Gravitite Sword": ("I", 62),
    "Valkyrie Pickaxe": ("I", 67), "Valkyrie Shovel": ("I", 68), "Valkyrie Axe": ("I", 66),
    "Valkyrie Lance": ("I", 37),
    "Valkyrie Helmet": ("I", 81), "Valkyrie Chestplate": ("I", 82), "Valkyrie Leggings": ("I", 83),
    "Valkyrie Boots": ("I", 84), "Valkyrie Gloves": ("I", 85), "Valkyrie Cape": ("I", 94),
    "Phoenix Helmet": ("I", 89), "Phoenix Chestplate": ("I", 90), "Phoenix Leggings": ("I", 91),
    "Phoenix Boots": ("I", 92), "Phoenix Gloves": ("I", 93),
    # ItemColouredArmor: vanilla iron (Neptune: chain) armour icons, tinted
    "Obsidian Helmet": ("V", 2, 1774663), "Obsidian Chestplate": ("V", 18, 1774663),
    "Obsidian Leggings": ("V", 34, 1774663), "Obsidian Boots": ("V", 50, 1774663),
    "Gravitite Helmet": ("V", 2, 15160027), "Gravitite Chestplate": ("V", 18, 15160027),
    "Gravitite Leggings": ("V", 34, 15160027), "Gravitite Boots": ("V", 50, 15160027),
    "Zanite Helmet": ("V", 2, 7412456), "Zanite Chestplate": ("V", 18, 7412456),
    "Zanite Leggings": ("V", 34, 7412456), "Zanite Boots": ("V", 50, 7412456),
    "Neptune Helmet": ("V", 1, 2512127), "Neptune Chestplate": ("V", 17, 2512127),
    "Neptune Leggings": ("V", 33, 2512127), "Neptune Boots": ("V", 49, 2512127),
    "Sentry Boots": ("I", 78),
    "Iron Bubble": ("I", 35),
    "Pig Slayer": ("I", 52),
    "Vampire Blade": ("I", 69),
    "Flaming Sword": ("I", 88),
    "Holy Sword": ("I", 87),
    "Lightning Sword": ("I", 86),
    "Lightning Knife": ("I", 39),
    "Gummie Swet": ("I", 30, 8765927),
    "Blue Gummie Swet": ("I", 30, 8765927),
    "Gold Gummie Swet": ("I", 30, 16777087),
    "Hammer of Notch": ("I", 32),
    "Cloud Staff": ("I", 17),
    "Phoenix Bow": ("I", 44),
    "Life Shard": ("I", 38),
    "Shield of Repulsion": ("I", 54),
    "Iron Ring": ("I", RING, 16777215), "Gold Ring": ("I", RING, 16776994),
    "Zanite Ring": ("I", RING, 7412456), "Ice Ring": ("I", RING, 9823975),
    "Iron Pendant": ("I", PENDANT, 16777215), "Gold Pendant": ("I", PENDANT, 16776994),
    "Zanite Pendant": ("I", PENDANT, 7412456), "Ice Pendant": ("I", PENDANT, 9823975),
    "Swet Cape": ("I", 2),
    "Agility Cape": ("I", 3),
    "Regeneration Stone": ("I", 53),
    "Invisibility Cloak": ("I", 34),
    "White Cape": ("I", CAPE), "Red Cape": ("I", CAPE, 15208721),
    "Yellow Cape": ("I", CAPE, 13486862), "Blue Cape": ("I", CAPE, 1277879),
    "Leather Gloves": ("I", GLOVE, 12999733), "Iron Gloves": ("I", GLOVE, 14540253),
    "Gold Gloves": ("I", GLOVE, 15396439), "Diamond Gloves": ("I", GLOVE, 3402699),
    "Zanite Gloves": ("I", GLOVE, 7412456), "Gravitite Gloves": ("I", GLOVE, 15160027),
    "Obsidian Gloves": ("I", GLOVE, 1774663), "Neptune Gloves": ("I", GLOVE_CHAIN, 2512127),
    "Cloud Parachute": ("I", 16),
    "Golden Parachute": ("I", 16, 16777087),
    "Blue Berry": ("I", 75),
    "White Apple": ("I", 76),
    "Swetty Ball": ("I", 77),
    "Ginger Bread Man": ("I", 72),
    "Candy Cane": ("I", 73),
    "Candy Sword": ("I", 74),
}


def tile(sheet, index, tint=None):
    n = sheet.width // 16
    x, y = index % 16 * n, index // 16 * n
    t = sheet.crop((x, y, x + n, y + n)).convert("RGBA")
    if tint is not None and tint != 0xFFFFFF:
        r, g, b, a = t.split()
        mul = [(tint >> 16) & 255, (tint >> 8) & 255, tint & 255]
        r, g, b = (c.point(lambda v, m=m: v * m // 255) for c, m in zip((r, g, b), mul))
        t = Image.merge("RGBA", (r, g, b, a))
    return t.resize((64, 64), Image.NEAREST)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--zip", default=CACHE / "Aether_v1.9_Pre-release_3_Minecraft_1.2.5.zip", type=Path)
    ap.add_argument("--jar", default=CACHE / "minecraft-1.2.5-client.jar", type=Path)
    ap.add_argument("--port-res", default=Path.home() / "e0" / "aether-mp-port" / "res", type=Path)
    ap.add_argument("--compass-res", default=Path.home() / "e0" / "enigmatica-zero" / "src" / "compass" / "res", type=Path)
    ap.add_argument("--out", default=REPO / "files", type=Path)
    ap.add_argument("--force", action="store_true", help="overwrite existing files of the same name")
    a = ap.parse_args()
    archives = {"aether": zipfile.ZipFile(a.zip), "mc": zipfile.ZipFile(a.jar)}
    dirs = {"port": a.port_res, "compass": a.compass_res}

    def read(src, path):
        return (dirs[src] / path).read_bytes() if src in dirs else archives[src].read(path)

    sheets = {k: Image.open(io.BytesIO(read(src, path))).convert("RGBA") for k, (src, path) in SHEETS.items()}
    a.out.mkdir(parents=True, exist_ok=True)
    written, skipped = [], []
    for name, spec in {**BLOCKS, **ITEMS, **E0}.items():
        f = a.out / (name.replace(":", "-").replace("/", "-") + ".png")
        if f.exists() and not a.force:
            skipped.append(name)
            continue
        tile(sheets[spec[0]], *spec[1:]).save(f, optimize=True)
        written.append(name)
    print(f"{len(written)} written, {len(skipped)} skipped (exist; --force to overwrite): {', '.join(skipped) or '-'}")


if __name__ == "__main__":
    main()
