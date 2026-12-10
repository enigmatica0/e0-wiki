#!/usr/bin/env python3
"""Generate recipe/research wiki content from recipes.json (tools/tc2/extract_recipes.py).

Writes list pages and inserts a generated "recipes" block into each item page:
  <!-- generated:recipes begin --> ... <!-- generated:recipes end -->
Re-running replaces the block; text outside it is left alone.

usage: gen_recipes.py recipes.json
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

PAGES = Path(__file__).resolve().parents[2] / "pages"
D = json.load(open(sys.argv[1]))
CATEGORY = ["Lost", "Forbidden", "Tainted", "Eldritch"]
DIFFICULTY = ["Trivial", "Easy", "Moderate", "Hard", "Tricky", "Tortuous"]
BEGIN, END = "<!-- generated:recipes begin -->", "<!-- generated:recipes end -->"
UBEGIN, UEND = "<!-- generated:uses begin -->", "<!-- generated:uses end -->"
PROJECTS = {r["index"]: r for r in D["research"]}
VANILLA = set(D.get("vanilla_names", []))
FILES = Path(__file__).resolve().parents[2] / "files"


def icon_file(name):
    """Wiki file name of an item's icon or block render, or None. ':' is not allowed in file names."""
    fn = name.replace(":", "-").replace("/", "-") + ".png"
    return fn if (FILES / fn).exists() else None


def name(s):
    n = s["item"]
    if n.endswith(": "):  # Discovery: / Theory: are named after their project
        n = n[:-2]
    return n


def link(s, count=True):
    """Inline item reference with icon, for lists and prose."""
    if not isinstance(s, dict):
        return str(s)
    n = name(s)
    if n in VANILLA:
        ic = icon_file("MC " + n)
        t = f"{{{{Item|mcw:{n}|{n}|icon={ic}|size=24px}}}}" if ic else f"[[mcw:{n}|{n}]]"
    else:
        ic = icon_file(n)
        t = f"{{{{Item|{n}|icon={ic}|size=24px}}}}" if ic else f"[[{n}]]"
    if s.get("anymeta") and n in ("Wool", "Dye", "Wooden Planks", "Wood", "Sapling", "Leaves"):
        t += " (any)"
    if count and s.get("count", 1) > 1:
        t += f" ×{s['count']}"
    return t


def slot(s, size=None):
    """Crafting grid / scroll cell."""
    if not isinstance(s, dict):
        return str(s)
    n = name(s)
    parts = [n]
    if n in VANILLA:
        parts.append(f"link=mcw:{n}")
        ic = icon_file("MC " + n)
        if ic:
            parts.append(f"icon={ic}")
    else:
        ic = icon_file(n)
        if ic:
            parts.append(f"icon={ic}")
    if s.get("count", 1) > 1:
        parts.append(f"n={s['count']}")
    if size:
        parts.append(f"size={size}")
    return "{{Slot|" + "|".join(parts) + "}}"


def scroll(rec, p, kind):
    """Thaumonomicon-style recipe (Template:Scroll), as GuiDiscovery draws it."""
    title = p["name"] if p else name(rec["result"])
    out = ["{{Scroll", f"|title={title}"]
    if kind == "craft":
        out.append("|type=craft")
        if rec.get("shapeless"):
            cells = {f"{'ABC'[i % 3]}{i // 3 + 1}": x for i, x in enumerate(rec["ingredients"])}
        else:
            cells = {f"{'ABC'[c]}{r + 1}": rec["key"][ch] for r, row in enumerate(rec["pattern"])
                     for c, ch in enumerate(row) if ch != " " and ch in rec["key"]}
        out += [f"|{k}={slot(v, '24px')}" for k, v in cells.items()]
    else:
        dark = rec.get("dark")
        v = rec["vis"]
        out.append("|type=dark" if dark else "|type=infusion")
        out.append(f"|vis={v * 2 // 3} Vis / {v // 3} Taint" if dark else f"|vis={v} Vis")
        out += [f"|i{k + 1}={slot(x, '24px')}" for k, x in enumerate(rec["ingredients"])]
    out.append(f"|out={slot(rec['result'], '24px')}")
    if p and p.get("text"):
        out.append(f"|text={p['text']}")
    return "\n".join(out) + "\n}}"


def page_path(title):
    return PAGES / (title.replace(" ", "_").replace("/", "%2F").replace(":", "%3A") + ".wiki")


def grid(rec):
    res = rec["result"]
    out = ["{{Crafting"]
    if rec.get("shapeless"):
        cells = [slot(x) for x in rec["ingredients"]]
        for i, c in enumerate(cells):
            out.append(f"|{'ABC'[i % 3]}{i // 3 + 1}={c}")
        out.append("|shapeless=1")
    else:
        for r, row in enumerate(rec["pattern"]):
            for c, ch in enumerate(row):
                if ch != " " and ch in rec["key"]:
                    out.append(f"|{'ABC'[c]}{r + 1}={slot(rec['key'][ch])}")
    out.append(f"|Output={slot(res)}")
    return "".join(out[:1]) + "\n" + "\n".join(out[1:]) + "\n}}"


def infusion_line(rec):
    kind = link({"item": "Dark Infuser" if rec["dark"] else "Thaumic Infuser"})
    ings = ", ".join(link(x) for x in rec["ingredients"])
    return kind, ings


def requisite_names(idx):
    return [link({"item": PROJECTS[r]["name"]}) if PROJECTS[r]["type"] != 4 else PROJECTS[r]["name"]
            for r in D["requisites"].get(str(idx), []) if r in PROJECTS]


# ------------------------------------------------------------ collect per result
by_result = defaultdict(list)  # title -> list of (kind, payload, project)
for rec in D["crafting"]:
    by_result[name(rec["result"])].append(("craft", rec, None))
for rec in D["infusion"]:
    by_result[name(rec["result"])].append(("infuse", rec, None))
for p in D["research"]:
    rec = p["recipe"]
    if not rec or "result" not in rec:
        continue
    kind = "craft" if p["type"] in (0, 1) else "infuse"
    by_result[name(rec["result"])].append((kind, rec, p))
for a in D["addons"]:
    rec = a["recipe"]
    if rec and "result" in rec:
        p = PROJECTS.get(a["project"])
        by_result[name(rec["result"])].append(("craft" if "pattern" in rec or rec.get("shapeless") else "infuse", rec, p))


def research_note(p):
    if not p:
        return ""
    return f"Requires the research [[List of research#{p['name']}|{p['name']}]].\n"


def recipe_block(title):
    parts = []
    seen = set()
    for kind, rec, p in by_result[title]:
        key = json.dumps(rec, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        if kind == "craft":
            parts.append(("Crafting", research_note(p) + (scroll(rec, p, "craft") if p else grid(rec))))
        else:
            where, ings = infusion_line(rec)
            cost = (f"{rec['vis'] * 2 // 3} [[vis]] and {rec['vis'] // 3} [[taint|tainted vis]]" if rec.get("dark")
                    else f"{rec['vis']} [[vis]]")
            parts.append(("Infusion", research_note(p) + scroll(rec, p, "infuse") + "\n\n"
                          + f"Made in the {where} from {ings}, using {cost}."))
    out = []
    for section in ("Crafting", "Infusion"):
        bodies = [b for s, b in parts if s == section]
        if bodies:
            out.append(f"=== {section} ===\n" + "\n\n".join(bodies))
    return "\n\n".join(out)


def insert_block(title, block):
    """Insert/replace the generated block for `title`. Redirect pages are followed and the
    block goes into the target under a heading named after the item."""
    path = page_path(title)
    if not path.exists():
        return False
    text = path.read_text()
    m = re.match(r"#REDIRECT \[\[([^\]#|]+)", text)
    heading = ""
    if m:
        path = page_path(m.group(1))
        if not path.exists():
            return False
        text = path.read_text()
        heading = f"=== {title} ===\n"
        block = re.sub(r"^=== (.*) ===$", r"==== \1 ====", block, flags=re.M)
    begin = BEGIN.replace("begin", f"{title} begin") if heading else BEGIN
    end = END.replace("end", f"{title} end") if heading else END
    gen = f"{begin}\n{heading}{block}\n{end}"
    if begin in text:
        text = re.sub(re.escape(begin) + ".*?" + re.escape(end), lambda _: gen, text, flags=re.S)
    else:
        if not heading:
            # drop hand-written recipe sections the generated block supersedes
            text = re.sub(r"\n=== ?(Crafting|Infusion|Infusing) ?===\n.*?(?=\n==|\Z)", "\n", text, flags=re.S)
        m = re.search(r"^== ?Obtaining ?==\s*\n", text, re.M)
        if m:
            # after any generated blocks already at the top of Obtaining
            pos = m.end()
            while True:
                n = re.match(r"<!-- generated:recipes .*?end -->\n*", text[pos:], re.S)
                if not n:
                    break
                pos += n.end()
            text = text[:pos] + gen + "\n\n" + text[pos:]
        else:
            m = re.search(r"^==[^=]", text, re.M)
            pos = m.start() if m else len(text)
            text = text[:pos] + "== Obtaining ==\n" + gen + "\n\n" + text[pos:]
    path.write_text(re.sub(r"\n{3,}", "\n\n", text))
    return True


def ingredients(rec):
    if "key" in rec:
        return list(rec["key"].values())
    return list(rec.get("ingredients", []))


def redirect_target(title):
    path = page_path(title)
    if path.exists():
        m = re.match(r"#REDIRECT \[\[([^\]#|]+)", path.read_text())
        if m:
            return m.group(1).strip()
    return None


uses = defaultdict(dict)  # ingredient title -> {result title: (kind, project)}
for title, entries in by_result.items():
    for kind, rec, p in entries:
        for ing in ingredients(rec):
            if isinstance(ing, dict):
                k = "crafting" if kind == "craft" else ("dark infusion" if rec.get("dark") else "infusion")
                key = name(ing)
                if ing.get("anymeta") and redirect_target(key):  # any variant: list on the group page
                    key = redirect_target(key)
                uses[key].setdefault(title, (k, p))


def uses_block(ing):
    rows = []
    for res, (kind, p) in sorted(uses[ing].items()):
        rows.append(f"* {link({'item': res})} ({kind}{', research ' + p['name'] if p else ''})")
    return "=== Used in ===\n" + "\n".join(rows)


def insert_uses(title, block):
    path = page_path(title)
    if not path.exists() or title in VANILLA:
        return False
    text = path.read_text()
    m = re.match(r"#REDIRECT \[\[([^\]#|]+)", text)
    heading = ""
    if m:
        path = page_path(m.group(1))
        if not path.exists():
            return False
        text = path.read_text()
        heading = f"==== {title} ====\n"
        block = block.replace("=== Used in ===\n", "")
    begin = UBEGIN.replace("begin", f"{title} begin") if heading else UBEGIN
    end = UEND.replace("end", f"{title} end") if heading else UEND
    if heading:
        block = ("=== Used in ===\n" if f"<!-- generated:uses " not in text else "") + heading + block
    gen = f"{begin}\n{block}\n{end}"
    if begin in text:
        text = re.sub(re.escape(begin) + ".*?" + re.escape(end), lambda _: gen, text, flags=re.S)
    else:
        m = re.search(r"^== ?Usage ?==\s*\n", text, re.M)
        if m:
            pos = m.end()
            while True:
                n = re.match(r"<!-- generated:uses .*?end -->\n*", text[pos:], re.S)
                if not n:
                    break
                pos += n.end()
            text = text[:pos] + gen + "\n\n" + text[pos:]
        else:
            m = re.search(r"^== ?(Mechanics|Notes|See also) ?==", text, re.M) or re.search(r"^\[\[Category:", text, re.M)
            pos = m.start() if m else len(text)
            text = text[:pos] + "== Usage ==\n" + gen + "\n\n" + text[pos:]
    path.write_text(re.sub(r"\n{3,}", "\n\n", text))
    return True


# ------------------------------------------------------------ list pages
def crafting_list():
    rows = ["The following items are made on a crafting table. Recipes marked with a research entry become available once that research is completed (see [[Research]]).",
            "", '{| class="wikitable sortable"', "! Result !! Recipe !! Research"]
    entries = [(name(r["result"]), r, None) for r in D["crafting"]]
    entries += [(p["name"], p["recipe"], p) for p in D["research"] if p["type"] in (0, 1)]
    entries += [(name(a["recipe"]["result"]), a["recipe"], PROJECTS.get(a["project"])) for a in D["addons"]
                if a["recipe"] and ("pattern" in a["recipe"] or a["recipe"].get("shapeless"))]
    for title, rec, p in sorted(entries, key=lambda e: e[0]):
        rows.append("|-")
        rows.append(f"| {link(rec['result'], count=False)} || {grid(rec)} || {p['name'] if p else '—'}")
    rows.append("|}")
    return "\n".join(rows) + "\n\n[[Category:Lists]] [[Category:Thaumcraft 2]]\n"


def infusion_list():
    rows = ["[[Thaumic Infuser]] and [[Dark Infuser]] recipes. The infuser consumes the listed [[vis]] while it works; the Dark Infuser splits the recipe cost into two thirds vis and one third tainted vis (half and half with the [[Concentrated Evil]] upgrade). See the machine pages for speed and vis draw.",
            "", '{| class="wikitable sortable"', "! Result !! Machine !! Ingredients !! Vis !! Research"]
    entries = [(r, None) for r in D["infusion"]]
    entries += [(p["recipe"], p) for p in D["research"] if p["type"] in (2, 3)]
    entries += [(a["recipe"], PROJECTS.get(a["project"])) for a in D["addons"] if a["recipe"] and "vis" in a["recipe"]]
    seen = set()
    for rec, p in sorted(entries, key=lambda e: name(e[0]["result"])):
        key = json.dumps(rec, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        where, ings = infusion_line(rec)
        rows.append("|-")
        vis = f"{rec['vis'] * 2 // 3} vis + {rec['vis'] // 3} taint" if rec.get("dark") else rec["vis"]
        rows.append(f"| {link(rec['result'])} || {where} || {ings} || {vis} || {link({'item': p['name']}) if p and p['type'] != 4 else (p['name'] if p else '—')}")
    rows.append("|}")
    return "\n".join(rows) + "\n\n[[Category:Lists]] [[Category:Thaumcraft 2]]\n"


def vis_values():
    rows = ["The '''vis value''' of an item is the amount of [[vis]] it gives when melted in a [[Crucible]], before the crucible's conversion rate is applied. It also sets the item's research value in the [[Quaesitum]] (see [[List of research#Research items|research items]]).",
            "", "== Derived values ==",
            "Items not in the table below get a value from their recipe the first time they are melted, and the result is cached:",
            "* An item made in the [[Thaumic Infuser]] or [[Dark Infuser]] is worth the infusion's vis cost plus the value of each ingredient.",
            "* Otherwise the first crafting recipe that makes the item is used: the values of its ingredients are added up and divided by the number of items the recipe makes. Ingredients are not derived in turn, so each one needs a listed value or a value cached from being melted earlier. If any ingredient is worth 0, the item is worth 0.",
            "* Items with no recipe and no listed value are worth 0 and cannot be melted.",
            "", "== Base values ==",
            '{| class="wikitable sortable"', "! Item !! Vis"]
    seen = {}
    for r in D["crucible"]:
        seen[r["item"]] = r["vis"]
    for item, vis in sorted(seen.items()):
        v = int(vis) if float(vis).is_integer() else vis
        rows.append(f"|-\n| {link({'item': item}, count=False)} || {v}")
    rows.append("|}")
    return "\n".join(rows) + "\n\n[[Category:Lists]] [[Category:Mechanics]] [[Category:Thaumcraft 2]]\n"


def research_list():
    unlockers = defaultdict(list)
    for ri in D["research_items"]:
        for pidx in ri["projects"] or []:
            unlockers[pidx].append(ri)
    rows = ["Every research entry in Thaumcraft as played in Enigmatica Zero (2.1.6d with the pack's additions, listed last). Research is started from a [[Theory]] produced in the [[Quaesitum]]; the category decides which [[Knowledge Fragment|knowledge fragments]] advance it. Completing research produces a [[Discovery]], which unlocks the recipe listed.",
            "", '{| class="wikitable sortable"',
            "! Research !! Category !! Difficulty !! Unlocks !! Prerequisites !! Specific items"]
    for p in D["research"]:
        rec = p["recipe"] or {}
        if p["type"] == 4:
            unlock = f"[[{rec.get('enchantment')}]] enchantment"
        elif p["type"] in (0, 1):
            unlock = "Crafting recipe"
        elif p["type"] == 5:
            unlock = "Building it (no recipe)"
        else:
            unlock = ("Dark infusion" if p["type"] == 3 else "Infusion") + f" ({rec.get('vis')} vis)"
        reqs = ", ".join(requisite_names(p["index"])) or "—"
        items = ", ".join(link(ri["item"], count=False) for ri in unlockers.get(p["index"], [])) or "—"
        title = p["name"] if p["type"] == 4 else link({"item": p["name"]})
        anchor = '{{anchor|' + p["name"] + '}}'
        rows.append("|-")
        rows.append(f"| {anchor}{title}{' (restricted)' if p['restricted'] else ''} || {CATEGORY[p['category']]} || "
                    f"{DIFFICULTY[p['difficulty']] if 0 <= p['difficulty'] < 6 else p['difficulty']} || {unlock} || {reqs} || {items}")
    rows.append("|}")
    rows += ["", "== Research items ==",
             "Items with fixed research properties in the [[Quaesitum]]. ''Value'' is the item's research value; ''category'' is the research category it produces. ''Specific research'' lists entries the item can lead to directly.",
             "",
             "Any other item that can be melted in a [[Crucible]] has a research value of the square root of its [[Item vis values|vis value]], rounded, minimum 1. Its category is chosen at random each time: Lost 94%, Forbidden 3%, Tainted 2%, Eldritch 1%.",
             "", '{| class="wikitable sortable"', "! Item !! Value !! Category !! Specific research"]
    for ri in sorted(D["research_items"], key=lambda r: name(r["item"])):
        val = "from vis value" if ri["value"] == -1 else ri["value"]
        cat = CATEGORY[ri["category"]] if 0 <= ri["category"] < 4 else "random"
        spec = ", ".join(link({"item": PROJECTS[i]["name"]}) if PROJECTS[i]["type"] != 4 else PROJECTS[i]["name"]
                         for i in (ri["projects"] or []) if i in PROJECTS) or "—"
        rows.append(f"|-\n| {link(ri['item'], count=False)} || {val} || {cat} || {spec}")
    rows.append("|}")
    return "\n".join(rows) + "\n\n[[Category:Research]] [[Category:Lists]] [[Category:Thaumcraft 2]]\n"


(PAGES / "Crafting_recipes.wiki").write_text(crafting_list())
(PAGES / "Infusion_recipes.wiki").write_text(infusion_list())
(PAGES / "Item_vis_values.wiki").write_text(vis_values())
(PAGES / "List_of_research.wiki").write_text(research_list())
(PAGES / "Template" / "Anchor.wiki").write_text('<span id="{{{1}}}"></span><noinclude>Adds a link target: <code><nowiki>{{anchor|Name}}</nowiki></code> makes <code><nowiki>[[Page#Name]]</nowiki></code> work.</noinclude>\n')

missing, done = [], 0
for title in sorted(by_result):
    if title in VANILLA:
        continue
    if insert_block(title, recipe_block(title)):
        done += 1
    else:
        missing.append(title)
print(f"recipe blocks: {done} pages; no page for: {missing}", file=sys.stderr)
# enchantment research: scroll on the enchantment's page
for p in D["research"]:
    if p["type"] == 4 and p.get("text"):
        block = (f"=== Research ===\n{research_note(p)}"
                 f"{{{{Scroll\n|type=ench\n|title={p['name']} Enchantment\n|text={p['text']}\n}}}}")
        insert_block(p["name"], block)
u = sum(insert_uses(t, uses_block(t)) for t in sorted(uses))
print(f"'used in' blocks: {u}", file=sys.stderr)
