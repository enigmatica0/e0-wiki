#!/usr/bin/env python3
"""Extract every recipe and research entry from Thaumcraft 2's decompiled Config.java.

A tiny interpreter runs the bodies of initRecipes/initInfusing/initSmelting/initResearch
(local int variables, for loops, the recipe/research API calls) and records the calls.
Item references are resolved to in-game display names from the mod's own name tables.

usage: extract_recipes.py <tc-port-source-root> > recipes.json
  (root contains common/thaumcraft/Config.java)
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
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


# ---------------------------------------------------------------- tokenizer / interpreter

TOK = re.compile(r'\s+|//[^\n]*|/\*.*?\*/|("(?:\\.|[^"\\])*")|(\'(?:\\.|[^\'\\])\')|(\d+\.\d*F?|\d+F|\d+)|([A-Za-z_]\w*)|(\+\+|<=|>=|==|!=|&&|\|\||[-+*/<>=!(){}\[\];,.?:])', re.S)


def tokenize(s):
    out = []
    for m in TOK.finditer(s):
        if m.group(1):
            out.append(("str", json.loads(m.group(1))))
        elif m.group(2):
            out.append(("chr", m.group(2)[1:-1]))
        elif m.group(3):
            t = m.group(3).rstrip("F")
            out.append(("num", float(t) if "." in t else int(t)))
        elif m.group(4):
            out.append(("id", m.group(4)))
        elif m.group(5):
            out.append(("op", m.group(5)))
    return out


class Opaque(str):
    pass


class Interp:
    def __init__(self, toks):
        self.t, self.i, self.env = toks, 0, {}
        self.out = {"crafting": [], "infusion": [], "crucible": [], "smelting": [], "research": [],
                    "research_items": [], "requisites": {}, "addons": []}

    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", None)

    def eat(self, v=None):
        tok = self.t[self.i]
        if v is not None and tok[1] != v:
            raise SyntaxError(f"expected {v!r} got {tok!r} at {self.i}: {self.t[self.i-5:self.i+5]}")
        self.i += 1
        return tok

    # statements
    def block(self):
        self.eat("{")
        while self.peek()[1] != "}":
            self.stmt()
        self.eat("}")

    def stmt(self):
        k, v = self.peek()
        if v == "{":
            return self.block()
        if v == "for":
            return self.for_stmt()
        if v == "if":
            self.eat("if"); self.eat("("); cond = self.expr(); self.eat(")")
            start = self.i
            if cond:
                self.stmt()
            else:
                self.skip_stmt()
            if self.peek()[1] == "else":
                self.eat("else")
                if cond:
                    self.skip_stmt()
                else:
                    self.stmt()
            return
        if v in ("int", "float", "boolean", "String", "Object", "ItemStack") and self.peek(1)[0] == "id" and self.peek(2)[1] == "=":
            self.eat(); name = self.eat()[1]; self.eat("=")
            self.env[name] = self.expr()
            self.eat(";")
            return
        if k == "id" and self.peek(1)[1] == "=" :
            name = self.eat()[1]; self.eat("="); self.env[name] = self.expr(); self.eat(";")
            return
        self.expr()
        self.eat(";")

    def skip_stmt(self):
        if self.peek()[1] == "{":
            depth = 0
            while True:
                v = self.eat()[1]
                depth += v == "{"
                depth -= v == "}"
                if depth == 0:
                    return
        while self.eat()[1] != ";":
            pass

    def for_stmt(self):
        self.eat("for"); self.eat("("); self.eat("int")
        var = self.eat()[1]; self.eat("="); lo = self.expr(); self.eat(";")
        cond_start = self.i
        self.eat(var); op = self.eat()[1]; hi = self.expr(); self.eat(";")
        self.eat(var); self.eat("++"); self.eat(")")
        body = self.i
        end = None
        rng = range(lo, hi) if op == "<" else range(lo, hi + 1)
        for val in rng:
            self.env[var] = val
            self.i = body
            self.stmt()
            end = self.i
        if end is None:
            self.i = body
            self.skip_stmt()

    # expressions
    def expr(self):
        left = self.term()
        while self.peek()[1] in ("+", "-", "<", ">", "==", "&&", "||", "!="):
            op = self.eat()[1]
            right = self.term()
            if isinstance(left, (int, float)) and isinstance(right, (int, float)):
                left = {"+": left + right, "-": left - right, "<": left < right, ">": left > right,
                        "==": left == right, "!=": left != right}.get(op, Opaque("?"))
            elif op == "+" and isinstance(left, str) and isinstance(right, str):
                left = left + right
            else:
                left = Opaque(f"{left}{op}{right}")
        return left

    def term(self):
        left = self.unary()
        while self.peek()[1] in ("*", "/"):
            op = self.eat()[1]
            right = self.unary()
            left = left * right if op == "*" else left / right
        return left

    def unary(self):
        if self.peek()[1] == "-":
            self.eat()
            return -self.unary()
        if self.peek()[1] == "!":
            self.eat()
            v = self.unary()
            return (not v) if isinstance(v, bool) else Opaque("!")
        if self.peek()[1] == "(" and self.peek(1)[1] in ("int", "float") and self.peek(2)[1] == ")":
            self.eat(); self.eat(); self.eat()
            return self.unary()
        return self.primary()

    def args(self):
        self.eat("(")
        out = []
        while self.peek()[1] != ")":
            out.append(self.expr())
            if self.peek()[1] == ",":
                self.eat(",")
        self.eat(")")
        return out

    def primary(self):
        k, v = self.eat()
        if k in ("str", "num", "chr"):
            return Opaque(v) if k == "chr" else v
        if v == "(":
            e = self.expr(); self.eat(")")
            return e
        if v in ("true", "false"):
            return v == "true"
        if v == "null":
            return None
        if v == "new":
            typ = self.eat()[1]
            while self.peek()[1] == ".":
                self.eat(); typ += "." + self.eat()[1]
            if self.peek()[1] == "[":
                self.eat("[")
                if self.peek()[1] != "]":  # new int[N]: empty array
                    self.expr(); self.eat("]")
                    return []
                self.eat("]")
                self.eat("{")
                items = []
                while self.peek()[1] != "}":
                    items.append(self.expr())
                    if self.peek()[1] == ",":
                        self.eat(",")
                self.eat("}")
                return items
            a = self.args()
            if typ == "ItemStack":
                ref = a[0] if isinstance(a[0], str) else str(a[0])
                return stack(ref, a[1] if len(a) > 1 else 1, a[2] if len(a) > 2 else 0)
            return Opaque(f"new {typ}")
        # name chain / call
        name = v
        while True:
            if self.peek()[1] == ".":
                self.eat(); name += "." + self.eat()[1]
            elif self.peek()[1] == "(":
                a = self.args()
                r = self.call(name, a)
                if self.peek()[1] == ".":
                    name = Opaque("chain")  # e.g. RecipesInfuser.infusing().addInfusing
                    self.eat(); meth = self.eat()[1]
                    a2 = self.args()
                    return self.call(meth, a2)
                return r
            else:
                break
        if name in self.env:
            return self.env[name]
        if name.endswith(".blockID") or name.endswith(".shiftedIndex"):
            return Opaque(name.rsplit(".", 1)[0])
        return Opaque(name)

    def call(self, name, a):
        o = self.out
        short = name.split(".")[-1]
        if short in ("addRecipe", "addShapelessRecipe"):
            res = a[0]
            grid = a[1] if len(a) == 2 and isinstance(a[1], list) else a[1:]
            o["crafting"].append(craft(res, grid, short == "addShapelessRecipe"))
        elif short == "addInfusing":
            o["infusion"].append({"result": resolve(a[0]), "vis": a[1], "ingredients": resolve(a[2]), "dark": bool(len(a) > 3 and a[3])})
        elif short == "addSmelting" and name.startswith("FurnaceRecipes") is False and len(a) in (2, 3) and isinstance(a[-1], (int, float)):
            ref = str(a[0])
            meta = a[1] if len(a) == 3 else 0
            o["crucible"].append({"item": item_name(ref, meta), "vis": a[-1], **({"meta": meta} if len(a) == 3 else {})})
        elif short == "addSmelting":
            o["smelting"].append({"input": str(a[0]), "args": [str(x) for x in a[1:]]})
        elif short == "registerProject":
            idx = len(o["research"])
            cat, diff, rtype, recipe = a[0], a[1], a[2], a[3]
            entry = {"index": idx, "category": cat, "difficulty": diff, "type": rtype,
                     "restricted": bool(len(a) > 5 and a[5])}
            entry.update(project_recipe(rtype, recipe))
            o["research"].append(entry)
            return idx
        elif short == "registerProjectAddons":
            o["addons"].append({"project": a[0], **project_recipe(a[1], a[2])})
        elif short == "registerResearchRequisite":
            o["requisites"][a[0]] = a[1]
        elif short == "registerResearchItem":
            o["research_items"].append({"item": resolve(a[0]), "value": a[1], "category": a[2], "projects": a[3]})
        elif short == "getProperty":
            return Opaque(f"research.txt:{a[0]}")
        elif short == "infusing" or short == "smelting":
            return Opaque(short)
        return Opaque(f"{name}()")


def resolve(x):
    if isinstance(x, Stack):
        return x
    if isinstance(x, str) and (x.startswith(("Item.", "Block.", "mod_ThaumCraft."))):
        return stack(x)
    if isinstance(x, list):
        return [resolve(y) for y in x]
    return x


def craft(res, grid, shapeless):
    res, grid = resolve(res), resolve(grid)
    if shapeless:
        return {"result": res, "shapeless": True, "ingredients": [x for x in grid]}
    rows, key, i = [], {}, 0
    while i < len(grid) and isinstance(grid[i], str) and not isinstance(grid[i], Opaque):
        rows.append(grid[i]); i += 1
    while i + 1 < len(grid):
        key[str(grid[i])] = grid[i + 1]
        i += 2
    return {"result": res, "pattern": rows, "key": key}


def project_recipe(rtype, recipe):
    if rtype in (0, 1):
        return {"recipe": craft(recipe[0], recipe[1], rtype == 1)}
    if rtype in (2, 3):
        return {"recipe": {"result": resolve(recipe[0]), "vis": recipe[1], "ingredients": resolve(recipe[2]), "dark": rtype == 3}}
    if rtype == 4:
        return {"recipe": {"enchantment": LOCAL.get(str(recipe[0]), str(recipe[0]))}}
    return {"recipe": None}


def method_body(name):
    m = re.search(r"public static void " + name + r"\(\) \{", CONFIG)
    start = m.end() - 1
    depth = 0
    for j in range(start, len(CONFIG)):
        depth += CONFIG[j] == "{"
        depth -= CONFIG[j] == "}"
        if depth == 0:
            return CONFIG[start:j + 1]


def main():
    out = None
    for meth in ("initRecipes", "initInfusing", "initSmelting", "initResearch"):
        it = Interp(tokenize(method_body(meth)))
        if out is not None:
            it.out = out
        it.block()
        out = it.out
    # project names: result item display name or enchantment
    for r in out["research"]:
        rec = r["recipe"] or {}
        r["name"] = rec["result"]["item"] if "result" in rec else rec.get("enchantment", "?")
    out["vanilla_names"] = sorted(set(VANILLA.values()) | set(DYES) | set(WOOD))
    json.dump(out, sys.stdout, indent=1, default=str)


main()
