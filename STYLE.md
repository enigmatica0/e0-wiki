# Writing style

This wiki is a technical reference for the Enigmatica Zero modpack (Minecraft 1.2.5) as played on the server. Each mod is documented as the pack runs it: Thaumcraft 2.1.6d through its multiplayer port (tc-mp-port, `build/port`), the Aether (1.9 pre-release 3) through aether-mp-port, each with the pack's fixes and additions. Document what that game does, not the original mod; where Enigmatica Zero changed or added something, say so in a sentence (a Notes line for fixes). Write like the Minecraft Wiki: plain, factual, specific.
## Tone

- Third person, present tense. No "you" outside of guide pages (pages in [[Category:Guides]]).
- State facts plainly. "The crucible holds 500 vis", not "The crucible serves as a powerful vessel capable of holding up to 500 vis".
- Use numbers. Give the exact values from the code: ticks (and seconds, at 20 ticks per second), ranges in blocks, chances as percentages or "1 in N", costs, capacities.
- If the code shows a mechanic, describe what it does, including edge cases and limits. If it isn't clear from the code, leave it out. Never guess.
- No opinions, no hype, no speculation, no "players will love".

## Words and patterns to avoid

- Puffery: powerful, versatile, essential, crucial, vital, pivotal, robust, seamless, unique, incredible, invaluable, game-changing, a must-have.
- AI-isms: delve, tapestry, testament, intricate, multifaceted, leverage, showcase, foster, enhance, "serves as", "plays a key role", "it's worth noting", "In summary", "Overall".
- "Not only X but also Y", "It's not just X, it's Y".
- Sentences that end in an "-ing" clause that adds nothing ("…, making it a great choice for early game").
- Lists of three for rhythm. Use as many items as there really are.
- Hedging ("it appears that", "may potentially").
- Closing paragraphs that sum up the page.

## Markup

- MediaWiki wikitext only. No Markdown: no `**bold**`, no `#` headings, no backticks.
- Headings: `== Obtaining ==`, `=== Crafting ===`. Never put a level-1 `= ... =` heading.
- The first sentence names the subject in bold: `The '''Crucible''' is a block that…`.
- Link the first mention of another documented or vanilla thing: `[[Vis]]`, `[[Thaumium Ingot]]`, `[[mcw:Iron Ingot|Iron Ingot]]` (vanilla, Minecraft Wiki). Link each thing once per section at most.
- Tables use `{| class="wikitable"`.
- Code quotes: `<syntaxhighlight lang="java">…</syntaxhighlight>`. Use them only when they explain a mechanic better than prose (e.g. a formula). Most pages need none.

## Names

- Page titles are the in-game display names, title case as shown in game: "Thaumium Pickaxe", "Arcane Bore", "Wand of Fire".
- When an item has no readable display name in the code, use the name shown in its tooltip/research text, or the closest descriptive name, and note it.
- Vanilla items: use the Minecraft name ("Iron Ingot", "Redstone", "Glass Pane").
- Lowercase in running text for common nouns ("place a crucible on a fire") is fine; the page title and the bold lead keep capitals.

## Page layout

Blocks, items, machines:

1. `{{Infobox|...}}` (see Template:Infobox)
2. Lead: one or two sentences, what it is and what it is for.
3. `== Obtaining ==` (with `=== Crafting ===` using `{{Crafting}}`, `=== Crucible ===`, `=== Infusion ===`, `=== Natural generation ===`, as applicable)
4. `== Usage ==` (what it does; for machines: inputs, outputs, vis consumption, speed, GUI slots, redstone behaviour, upgrades)
5. `== Mechanics ==` (if there are non-obvious rules: formulas, ranges, timings)
6. `== Notes ==` (bugs, odd behaviour, multiplayer differences)
7. `== See also ==` (optional)
8. Categories, e.g. `[[Category:Blocks]] [[Category:Machines]]`

Mobs: Infobox, lead, `== Spawning ==`, `== Behavior ==`, `== Drops ==`, Notes, categories.

Mechanics pages (Aura, Vis, Taint, Flux…): lead, then sections by topic; tables for values. These may be long.

Every page gets its mod's category ([[Category:Thaumcraft 2]], [[Category:The Aether]]) as well as the type categories. Categories in use: Blocks, Items, Machines, Tools, Weapons, Armor, Accessories, Wands, Charms, Seals, Research, Mobs, Bosses, Dungeons, World generation, Mechanics, Enchantments, Guides, Void.

## Accuracy

- All numbers come from the source code. Prefer the actual constant over a remembered value.
- Mention config-dependent defaults as defaults ("block ID 242 by default").
- 1 vis/flux unit is whatever the code counts; don't convert to invented units.
