# e0-wiki

Source of [e0.wiki.varnaparna.fun](https://e0.wiki.varnaparna.fun), a wiki for the Enigmatica Zero modpack (Minecraft 1.2.5) as played on the server.

One wiki for the whole pack, so pages link to one another:

- **Thaumcraft 2**: hub page `Thaumcraft 2`, pages in `[[Category:Thaumcraft 2]]`. Merged from the former
  tc2.wiki.varnaparna.fun (repo `enigmatica0/tc2-wiki`, archived) on 2026-12-10 with its history; titles kept, so
  `https://tc2.wiki.varnaparna.fun/<path>` redirects (301) to the same path here (`deploy/tc2-redirect.nginx.conf`;
  the old main page goes to `Thaumcraft 2`).
- **The Aether**: hub page `The Aether`, pages in `[[Category:The Aether]]`, written from the multiplayer port's released
  code (aether-mp-port).
- Pack-wide pages: `Main Page`, `Terrain generation`.

Writing rules: `STYLE.md`. Shared templates: `Template:Infobox`, `Template:Crafting`, `Template:Slot`, `Template:Item`,
`Template:Scroll` (Thaumonomicon recipe), `Template:Structure` (3D multiblock view), `Template:Anchor`, `Template:Stub`.
Site JS/CSS (`MediaWiki:Common.js`, `MediaWiki:Common.css`) load the 3D block/structure viewer (`MediaWiki:TC2Viewer.js`).

## Two-way sync

`tools/sync.py` runs on the wiki host every 2 minutes (`deploy/e0-wiki-sync.timer`):

- **git → wiki:** files changed under `pages/` since the last run are saved by `SyncBot`; deleted files delete the page.
  Files under `files/` are uploaded as `File:<name>` when their content changes (git → wiki only).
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
| `files/Foo.png` | `File:Foo.png` |

Item and block icons in `files/` are named after the in-game display name (`Zanite Gemstone.png`; `:` and `/` become `-`),
vanilla icons `MC <name>.png`, Thaumcraft texture sheets `TC2 <sheet>.png`.

| Tool | Does |
|---|---|
| `tools/sync.py`, `tools/upload.py` | two-way sync (runs on the host), direct uploads |
| `tools/lint.py [--check]`, `tools/linkcheck.py` | Markdown leftovers in wikitext; red links |
| `tools/fetch_vanilla_icons.py` | vanilla `MC <name>.png` icons |
| `tools/tc2/` | Thaumcraft 2 generators (recipes, icons, block renders, structures, 3D viewer in `tools/tc2/widget/`) |
| `tools/aether/` | Aether icons cut from the mod's texture sheets |
| `tools/gallery/` | screenshot galleries: scenes from a spec built on a test server, shot in the headless client, written as a `<gallery>` page (`tools/gallery/README.md`) |

Spaces become `_`, `/` becomes `%2F`, `:` becomes `%3A`, the namespace is the directory.

## Uploading images

Either commit the image to `files/` (uploaded by the next sync run), or upload it directly as the bot:

```sh
WIKI_BOT_USER=SyncBot@sync WIKI_BOT_PASS=$(ssh rootvarnaparna cat /srv/e0-wiki/bot.pass) \
    python3 tools/upload.py screenshot.png=Terrain_example.png
```

`--delete Name.png` deletes `File:Name.png`. Allowed types: png, gif, jpg, jpeg, webp, svg; max 32 MB.

## Deployment (`deploy/`)

MediaWiki 1.43 LTS in Docker (SQLite) on `127.0.0.1:8096`, behind nginx + Let's Encrypt.
Host directory `/srv/e0-wiki`: `LocalSettings.php` (generated, holds secrets; includes `deploy/LocalSettings.extra.php`),
`data/` (SQLite), `images/` (uploads), `repo/` (this repo, used by the container and the sync),
`admin.pass` (user `Koskja`), `bot.pass` (bot password `SyncBot@sync`), `sync.env`, `deploy_key` (GitHub deploy key, write), `backups/`.
Extensions: ParserFunctions, Scribunto, TemplateStyles, SyntaxHighlight, Cite, CategoryTree, WikiEditor, CodeEditor, TemplateData.
Daily backups at 04:30 by `deploy/backup.sh` (`/etc/cron.d/e0-wiki-backup`, 14 days kept).

```sh
cd /srv/e0-wiki/repo/deploy && docker compose up -d --build   # after changing Dockerfile
journalctl -u e0-wiki-sync.service -n 50                      # sync log
```

## Generated content

Thaumcraft 2 (`TC_SRC` is the decompiled TC2 port source tree, `tc-mp-port/build/port` next to this checkout by
default; `TC_ZIP_DIR` holds the extracted original ThaumCraft2.1.6d.zip). Run from the repository root:

```sh
python3 tools/tc2/extract_recipes.py $TC_SRC > tools/tc2/build/recipes.json      # recipes, research, vis values
TC_ZIP_DIR=... TC_SRC=... PY=<python with Pillow> sh tools/tc2/build_images.sh   # icons, block renders, viewer data
python3 tools/tc2/gen_artifacts.py tools/tc2/build/recipes.json # artifact pages (rewrites them whole: run first)
python3 tools/tc2/gen_recipes.py tools/tc2/build/recipes.json   # recipe and "used in" blocks, list pages
python3 tools/tc2/add_table_icons.py            # icons in table cells naming items
python3 tools/tc2/gen_variants.py               # variant tables on grouped pages
python3 tools/tc2/gen_structures.py             # MediaWiki:Structures.json from the pack's E0Struct definitions
python3 tools/lint.py && python3 tools/linkcheck.py
```

Generated parts sit between `<!-- generated:... begin/end -->` markers; edit the text outside them.
`add_images.py`, `add_table_icons.py` and `gen_variants.py` work on all pages (an Aether page gets an icon the same way).

The Aether: see `tools/aether/` (icons from `sources/cache/Aether_v1.9_Pre-release_3_Minecraft_1.2.5.zip`).

