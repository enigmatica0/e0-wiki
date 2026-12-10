#!/usr/bin/env python3
"""Write the four artifact pages (Lost/Forbidden/Tainted/Eldritch Artifact) from code facts.

Variant names: ItemArtifact*.getItemDisplayName; rarity: ItemArtifact.getRarity (0-1 common,
2-3 uncommon, 4 rare, 5 epic); research value/category/specific research: registerResearchItem
(recipes.json). Drop sources below were read from the entity/block classes, ThaumCraftCore
.GenerateTreasure, TileVoidCube.generateEldritchChestContents and ThaumCraftEvents.dropRelic.

usage: gen_artifacts.py recipes.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
D = json.load(open(sys.argv[1]))
PROJ = {r["index"]: r["name"] for r in D["research"]}
RI = {r["item"]["item"]: r for r in D["research_items"]}
RARITY = ["Common", "Common", "Uncommon", "Uncommon", "Rare", "Epic"]

TYPES = {
    "Lost": ("Lost", 0, ["Ancient Pottery", "Tarnished Chalice", "Worn Statuette", "Ancient Weapon",
                         "Ancient Seal", "Ancient Stone Tablet"]),
    "Forbidden": ("Forbidden", 1, ["Cracked Wisp Shell", "Distorted Skull", "Inhuman Skull",
                                   "Darkened Crystal Eye", "Knotted Spite", "Tome of Forbidden Knowledge"]),
    "Tainted": ("Tainted", 2, ["Taint Spores", "Tainted Organ", "Tainted Fruit", "Tainted Branch",
                               "Intact Taintspore Pod", "Writhing Taint Tendrils"]),
    "Eldritch": ("Eldritch", 3, ["Shard of strange metal", "Eldritch Mechanism", "Opalescent Eye",
                                 "Disturbing Mirror", "Glowing Eldritch Device", "Eldritch Repository"]),
}
TAINT_MOBS = "[[Tainted Chicken]], [[Tainted Cow]], [[Tainted Pig]], [[Tainted Sheep]], [[Tainted Creeper]] and [[Tainted Villager]]"
SOURCES = {
    "Lost": [
        "[[Thaumic Slime]]s of size 3 or more: 1 in 9 chance on death, variant 0–4 at random (never the Ancient Stone Tablet).",
        "World generation chest loot, variants 0–5 (see [[Artifact#World generation chest loot]]).",
        "[[Relic Hunter]]: variants 0–1 from level I, 2–3 from level II, 4 from level III.",
    ],
    "Forbidden": [
        "[[Wisp]]s: Cracked Wisp Shell, when a wisp does not drop crystals (4 in 9 chance on death).",
        "[[Brainy Zombie]]s: Distorted Skull, 2 in 9 chance on death (if it does not drop a [[Zombie Brain]]).",
        "World generation chest loot, variants 0–5 (see [[Artifact#World generation chest loot]]).",
        "[[Relic Hunter]]: variants 0–1 from level I, 2–3 from level II, 4 from level III.",
    ],
    "Tainted": [
        f"{TAINT_MOBS}: Taint Spores (1 in 3), otherwise Tainted Organ (2 in 9), otherwise Writhing Taint Tendrils (1 in 50, about 0.9% overall).",
        "[[Taintweed]] and [[Glowing Taintweed]]: Taint Spores, 1 in 10 chance when broken.",
        "[[Grub]]s: Tainted Fruit, 1 in 10 chance on death.",
        "[[Tainted Leaves]]: Tainted Fruit or Tainted Branch (equal chance), 1 in 100 when broken or when they decay.",
        "[[Tainted Tree]]s: Tainted Branch, (2 + looting level) rolls at 50% each on death.",
        "Taintspore pods on [[Tainted Ground]]: Intact Taintspore Pod, 1 in 15 chance when broken (higher with Fortune).",
        "[[Relic Hunter]]: variants 0–1 from level II, 2–3 from level III.",
    ],
    "Eldritch": [
        "Chests in [[Void Lock]] chambers: mostly variants 0–1, less often 2–3, rarely 4 and 5.",
        "World generation chest loot: variants 0–3, rare (see [[Artifact#World generation chest loot]]).",
        "[[Relic Hunter]]: variants 0–1 from level II, 2–3 from level III.",
    ],
}


def fname(n):
    return n.replace(":", "-").replace("/", "-") + ".png"


for key, (cat, num, names) in TYPES.items():
    title = f"{key} Artifact"
    rows = ['{| class="wikitable"', "! Icon !! Metadata !! Name !! Rarity !! Research value !! Leads to research"]
    for meta, n in enumerate(names):
        ri = RI.get(n, {})
        spec = ", ".join(f"[[{PROJ[p]}]]" if not str(PROJ[p]).startswith("enchantment") else PROJ[p]
                         for p in (ri.get("projects") or []) if p in PROJ) or "—"
        icon = f"[[File:{fname(n)}|32px|{n}]]" if (ROOT / "files" / fname(n)).exists() else ""
        rows.append(f"|-\n| {icon} || {meta} || {{{{anchor|{n}}}}}'''{n}''' || {RARITY[meta]} || {ri.get('value', '?')} || {spec}")
    rows.append("|}")
    first = names[0]
    text = f"""{{{{Infobox
| image      = {fname(first)}
| type       = Item (6 variants)
| stack      = 64
}}}}
'''{key} Artifacts''' are six items used for [[research]] in the {cat} category (category {num}). Each variant has a fixed research value: higher rarities are worth more.

== Variants ==
{chr(10).join(rows)}

"Leads to research" lists research entries the item can produce a [[Theory]] for directly when researched in the [[Quaesitum]] (1 in 33 chance per attempt; 12 in 33 for restricted research).

== Obtaining ==
{chr(10).join("* " + s for s in SOURCES[key])}

== Usage ==
Artifacts are researched in the [[Quaesitum]], either in the main slot or in one of the two secondary slots. In the main slot, an artifact's research value sets how many [[Knowledge Fragment|Fragments of {cat} Knowledge]] it yields per cycle. In a secondary slot, it adds its full value to the success chance when its category matches the item being researched, and half its value otherwise. Each cycle can consume the artifacts used; rarer artifacts are less likely to be consumed. The exact formulas are on the [[Quaesitum]] page.

== See also ==
* [[Artifact]] – all artifact types and world generation chest loot
* [[List of research]]

[[Category:Items]] [[Category:Research]] [[Category:Thaumcraft 2]]
"""
    (ROOT / "pages" / f"{key}_Artifact.wiki").write_text(text)
print("wrote 4 artifact pages")
