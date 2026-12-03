# tc2-wiki

Source of [tc2.wiki.varnaparna.fun](https://tc2.wiki.varnaparna.fun), a wiki for Thaumcraft 2 (2.1.6d, Minecraft 1.2.5) as played in Enigmatica Zero (the multiplayer port with the pack's fixes and additions).

## Two-way sync

`tools/sync.py` runs on the wiki host every 2 minutes (`deploy/tc2-wiki-sync.timer`):

- **git → wiki:** files changed under `pages/` since the last run are saved by `SyncBot`; deleted files delete the page.
- **wiki → git:** pages edited on the wiki by people are committed here, authored as the wiki user.
- **Conflict** (same page changed in both places within one interval): git wins; the wiki revision stays in page history.

Edit either way. For bulk or generated changes, prefer git.

## Layout

| Path | Title |
|---|---|
| `pages/Main_Page.wiki` | `Main Page` |
| `pages/Template/Infobox_block.wiki` | `Template:Infobox block` |
| `pages/Module/Recipe.lua` | `Module:Recipe` (Lua, Scribunto) |
| `pages/Foo%2FBar.wiki` | `Foo/Bar` (subpage) |
| `pages/Arcane_Focus%3A_Air.wiki` | `Arcane Focus: Air` |

Spaces become `_`, `/` becomes `%2F`, `:` becomes `%3A`, the namespace is the directory.

## Deployment (`deploy/`)

MediaWiki 1.43 LTS in Docker (SQLite) on `127.0.0.1:8095`, behind nginx + Let's Encrypt.
Secrets (generated `LocalSettings.php`, bot password, deploy key) live only in `/srv/tc2-wiki` on the host.
Extensions: ParserFunctions, Scribunto, TemplateStyles, SyntaxHighlight, Cite, CategoryTree, WikiEditor, CodeEditor, TemplateData.
Daily backups by `deploy/backup.sh` (14 days kept).

## Generated content

Run after changing the mod data, models or page structure (`TC_SRC` is the decompiled TC2
port source tree; `TC_ZIP_DIR` holds the extracted original ThaumCraft2.1.6d.zip):

```sh
python3 tools/extract_recipes.py $TC_SRC > build/recipes.json      # recipes, research, vis values
TC_ZIP_DIR=... TC_SRC=... PY=<python with Pillow> sh tools/build_images.sh   # icons, block renders, viewer data
python3 tools/gen_artifacts.py build/recipes.json # artifact pages (rewrites them whole: run first)
python3 tools/gen_recipes.py build/recipes.json   # recipe and "used in" blocks, list pages
python3 tools/add_table_icons.py            # icons in table cells naming items
python3 tools/gen_variants.py               # variant tables on grouped pages
python3 tools/lint.py && python3 tools/linkcheck.py
```

Generated parts sit between `<!-- generated:... begin/end -->` markers; edit the text outside them.
