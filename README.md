# e0-wiki

Source of [e0.wiki.varnaparna.fun](https://e0.wiki.varnaparna.fun), a wiki for the Enigmatica Zero modpack (Minecraft 1.2.5) as played on the server.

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
