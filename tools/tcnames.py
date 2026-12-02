"""Thaumcraft 2 name tables shared by the extractors: item/block field -> in-game display name.

The port source root (containing common/thaumcraft/Config.java) comes from $TC_SRC.
"""
import os
import re
from pathlib import Path

ROOT = Path(os.environ.get("TC_SRC", Path(__file__).resolve().parents[2] / "tc-mp-port" / "build" / "port"))
COMMON = ROOT / "common"
CONFIG = (COMMON / "thaumcraft/Config.java").read_text()


# ---------------------------------------------------------------- names

VANILLA = {
    "Item.ingotIron": "Iron Ingot", "Item.ingotGold": "Gold Ingot", "Block.blockSteel": "Block of Iron",
    "Block.stoneOvenIdle": "Furnace", "Block.stairSingle": "Stone Slab", "Block.slowSand": "Soul Sand",
    "Item.lightStoneDust": "Glowstone Dust", "Block.cloth": "Wool", "Item.silk": "String",
    "Block.thinGlass": "Glass Pane", "Block.whiteStone": "End Stone", "Block.netherStalk": "Nether Wart",
    "Item.netherStalkSeeds": "Nether Wart", "Item.reed": "Sugar Cane", "Block.reed": "Sugar Cane",
    "Block.plantYellow": "Dandelion", "Block.plantRed": "Rose", "Block.pistonBase": "Piston",
    "Block.cobblestoneMossy": "Moss Stone", "Block.bookShelf": "Bookshelf", "Item.appleRed": "Apple",
    "Item.appleGold": "Golden Apple", "Item.porkRaw": "Raw Porkchop", "Item.porkCooked": "Cooked Porkchop",
    "Item.fishRaw": "Raw Fish", "Item.fishCooked": "Cooked Fish", "Item.beefRaw": "Raw Beef",
    "Item.beefCooked": "Steak", "Item.chickenRaw": "Raw Chicken", "Item.chickenCooked": "Cooked Chicken",
    "Item.rottenFlesh": "Rotten Flesh", "Item.goldNugget": "Gold Nugget", "Item.ghastTear": "Ghast Tear",
    "Item.bucketWater": "Water Bucket", "Item.bucketLava": "Lava Bucket", "Item.bucketMilk": "Milk Bucket",
    "Item.blazePowder": "Blaze Powder", "Item.blazeRod": "Blaze Rod", "Item.spiderEye": "Spider Eye",
    "Item.eyeOfEnder": "Eye of Ender", "Item.enderPearl": "Ender Pearl", "Item.glassBottle": "Glass Bottle",
    "Item.potion": "Water Bottle", "Item.slimeBall": "Slimeball", "Item.gunpowder": "Gunpowder",
    "Item.dyePowder": "Dye", "Item.bootsLeather": "Leather Boots", "Item.redstone": "Redstone",
    "Block.oreRedstone": "Redstone Ore", "Block.oreLapis": "Lapis Lazuli Ore", "Block.oreIron": "Iron Ore",
    "Block.oreGold": "Gold Ore", "Block.oreDiamond": "Diamond Ore", "Block.oreCoal": "Coal Ore",
    "Block.netherBrick": "Nether Brick", "Block.stairsNetherBrick": "Nether Brick Stairs",
    "Block.netherFence": "Nether Brick Fence", "Block.mushroomRed": "Red Mushroom",
    "Block.mushroomBrown": "Brown Mushroom", "Block.enchantmentTable": "Enchantment Table",
    "Block.dragonEgg": "Dragon Egg", "Block.deadBush": "Dead Bush", "Block.tallGrass": "Tall Grass",
    "Block.waterlily": "Lily Pad", "Block.web": "Cobweb", "Block.stoneBrick": "Stone Bricks",
    "Block.sandStone": "Sandstone", "Block.wood": "Wood", "Block.planks": "Wooden Planks",
    "Item.stick": "Stick", "Item.coal": "Coal", "Item.diamond": "Diamond", "Item.bone": "Bone",
    "Item.feather": "Feather", "Item.brick": "Brick", "Item.clay": "Clay", "Item.leather": "Leather",
    "Item.book": "Book", "Item.compass": "Compass", "Item.wheat": "Wheat", "Item.snowball": "Snowball",
    "Item.seeds": "Seeds", "Item.saddle": "Saddle", "Item.melon": "Melon", "Item.flint": "Flint",
    "Item.egg": "Egg", "Item.cauldron": "Cauldron", "Block.netherrack": "Netherrack", "Block.glass": "Glass",
    "Block.stone": "Stone", "Block.obsidian": "Obsidian", "Block.mycelium": "Mycelium", "Block.vine": "Vines",
    "Block.sapling": "Sapling", "Block.sand": "Sand", "Block.pumpkin": "Pumpkin", "Block.lever": "Lever",
    "Block.leaves": "Leaves", "Block.ice": "Ice", "Block.gravel": "Gravel", "Block.grass": "Grass Block",
    "Block.dirt": "Dirt", "Block.cobblestone": "Cobblestone", "Block.cactus": "Cactus",
}
for rec in ("13", "Cat", "Blocks", "Chirp", "Far", "Mall", "Mellohi", "Stal", "Strad", "Ward", "11"):
    VANILLA[f"Item.record{rec}"] = f"Music Disc ({rec.lower()})"
DYES = ["Ink Sac", "Rose Red", "Cactus Green", "Cocoa Beans", "Lapis Lazuli", "Purple Dye", "Cyan Dye",
        "Light Gray Dye", "Gray Dye", "Pink Dye", "Lime Dye", "Dandelion Yellow", "Light Blue Dye",
        "Magenta Dye", "Orange Dye", "Bone Meal"]
WOOD = ["Oak Wood", "Spruce Wood", "Birch Wood", "Jungle Wood"]


def class_file(cls):
    hits = list(COMMON.rglob(f"{cls}.java"))
    return hits[0].read_text() if hits else ""


def meta_names(src):
    """case N: return "X"; ... default/fallthrough return "Y" in getItemDisplayName/getItemNameIS."""
    m = re.search(r"(getItemDisplayName|getItemNameIS)\(ItemStack \w+\)\s*\{(.*?)\n   \}", src, re.S)
    if not m:
        return {}
    body, out, case = m.group(2), {}, None
    for tok in re.finditer(r'case (\d+):|return "([^"]*)"', body):
        if tok.group(1):
            case = int(tok.group(1))
        elif case is not None:
            out[case] = tok.group(2)
            case = None
        else:
            out.setdefault(0, tok.group(2))
    return out


FIELD_CLASS = dict(re.findall(r"mod_ThaumCraft\.(\w+) = new (\w+)\(", CONFIG))
for fld, ib in re.findall(r"registerBlock\(mod_ThaumCraft\.(\w+), (\w+)\.class\)", CONFIG):
    FIELD_CLASS[fld] = ib
ADDNAME = dict(re.findall(r'addName\(mod_ThaumCraft\.(\w+), "([^"]+)"\)', CONFIG))
LOCAL = dict(re.findall(r'addLocalization\("([^"]+)", "([^"]+)"\)', CONFIG))
UNLOC = {}
for fld, body in re.findall(r"mod_ThaumCraft\.(\w+) = new \w+\((.*?)\);", CONFIG, re.S):
    n = re.search(r'set(?:Item|Block)Name\("(\w+)"', body)
    if n:
        UNLOC[fld] = n.group(1)
for fld, a in ADDNAME.items():
    if a.startswith("tcb"):
        UNLOC.setdefault(fld, a)
META_CACHE = {}


def tc_name(fld, meta):
    if fld not in META_CACHE:
        META_CACHE[fld] = meta_names(class_file(FIELD_CLASS.get(fld, "")))
    names = META_CACHE[fld]
    unloc = UNLOC.get(fld)
    if unloc:
        for key in (f"tile.{unloc}.{meta}.name", f"item.{unloc}.name", f"tile.{unloc}.name"):
            if key in LOCAL:
                return LOCAL[key]
    if names and isinstance(meta, int) and meta >= 0:
        return names.get(meta, names.get(0))
    a = ADDNAME.get(fld)
    if a and not a.startswith("tcb"):
        return a
    if names:
        return names.get(0)
    return fld


def item_name(ref, meta=0):
    if ref.startswith("mod_ThaumCraft."):
        return tc_name(ref.split(".", 1)[1], meta)
    if ref == "Item.dyePowder" and isinstance(meta, int) and 0 <= meta < 16:
        return DYES[meta]
    if ref == "Block.wood" and isinstance(meta, int) and 0 <= meta < 4:
        return WOOD[meta]
    return VANILLA.get(ref, ref)


class Stack(dict):
    pass


def stack(ref, count=1, meta=0):
    name = item_name(ref, meta if meta != -1 else 0)
    s = Stack(item=name, count=count)
    if meta == -1:
        s["anymeta"] = True
    return s


