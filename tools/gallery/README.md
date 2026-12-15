# tools/gallery: screenshot galleries

`gallery.py` builds scenes (plants, trees, any blocks or world generators) on a throwaway test server, photographs
each one in the real 1.2.5 game client running headless, and writes the PNGs into `files/` and a `<gallery>` page into
`pages/`. What to show is a spec file (TOML); adding a picture means adding an `[[entry]]` to the spec and running the
tool again.

It lives in the wiki repo because its output is wiki content (like `tools/tc2`); it takes the pack as input: a
server release dir and the matching client pack from enigmatica-zero `tools/assemble.py`, and the MCP toolchain of
tc-mp-port (to compile its test mod).

```sh
python3 tools/gallery/gallery.py tools/gallery/specs/aether-flora.toml \
    --server-release ~/e0/build/server-release-0.15.0 --lock /path/to/testserver.lock --push
```

| Option | |
|---|---|
| `--server-release DIR` | server release dir (`assemble.py server`); copied, never changed |
| `--client-pack DIR` | client pack dir (`assemble.py client`); default `pack-<version>` or `pack-<version>-test` next to the release |
| `--port N` | test server port (default 25668) |
| `--lock FILE` (repeatable), `$GALLERY_LOCKS` | test-server slot locks: waits until it can `flock` one of them and holds it while the server runs |
| `--only a,b` | shoot only these entry ids (the page still lists all entries; the other images stay as they are) |
| `--page-only` | only rewrite the page from the spec (after editing texts) |
| `--no-page` | only the images |
| `--commit`, `--push` | commit the images and page in this repo; `--push` also `git pull --rebase` and pushes (the wiki sync uploads within 2 minutes) |
| `--keep` | keep the work dir (server world and console, client log, raw screenshots) |
| `--work DIR` | work dir, default `<workspace>/wt/gallery-<spec name>`; must not exist |
| `--xmx 2G` | heap of the server and of the client |
| `--tc DIR`, `--cache DIR` | tc-mp-port checkout (`$TC`) and the source cache (`$E0_CACHE`), default next to this checkout |

A run takes about 5 minutes for a dozen entries. Everything it starts (the server, Xvfb, the client) is its own child
process and is stopped at the end, also on an error or Ctrl-C; the work dir is deleted unless `--keep`.

## What it does

1. Compiles `mod/mod_E0Gallery.java` (MCP names) against tc-mp-port `build/lib/server-all-mcp.jar` and reobfuscates it
   with `Remap2` and `an/server_reobf.tsv` (as enigmatica-zero `tools/build_e0_mod.sh` does).
2. Copies the server release into the work dir with the mod added; `server.properties`: the port, offline, no
   whitelist, creative, no mob spawning, view distance 6.
3. Assembles the client: `minecraft.jar` from the vanilla client jar and Forge client zip in the cache plus the pack's
   client jar mod (`e0-jarmods/`, in `mmc-pack.json` order, without `META-INF`); LWJGL 2.9.3 from tc-mp-port `dl/lib`,
   the LWJGL and JInput natives from Maven Central (downloaded once into `$E0_CACHE/gallery/`); the game dir links the
   pack's mods and resources and copies its configs.
4. Starts the server, then (console commands to the mod) loads the chunks along the row of scenes, clears the air
   around it, and builds each entry's platform and blocks, then recomputes the light.
5. Starts Xvfb on a free display, and the client (`client/E0ClientLaunch.java`, which connects straight to the server)
   as the player `GalleryCam`. Once it has joined (`client/Key.java`, AWT Robot): a click on the game menu the
   unfocused client opened gives it focus, Escape closes the menu, E and Escape take the inventory hint away, F1 hides
   the HUD and the hand.
6. For each entry: the mod moves the player into the spec's dimension and holds it at the camera position every tick,
   keeps the time of day and clear weather, and removes any other entity near the scene; the tool waits, then takes
   screenshots (`magick import`) every 2 s until two in a row are the same (chunks arrived), crops and scales.
7. Writes `files/<file_prefix> - <name>.png` and the page `pages/<title>.wiki`: an existing page keeps everything
   outside `<!-- generated:gallery begin/end -->`, a new one gets the spec's `intro`, `outro` and `categories`.

## Spec format

```toml
title = "Aether flora gallery"          # page title
file_prefix = "Aether flora"            # image names: "<file_prefix> - <entry name>.png" (or the entry's file)
categories = ["The Aether"]             # for a new page
intro = "..."                           # wikitext before the gallery (new page)
outro = "..."                           # wikitext after it (new page)

dimension = 3                           # where the scenes are built (0 overworld, 3 the Aether)
time = 6000                             # time of day kept while shooting (-1: leave it)
seed = "gallery"                        # level seed of the test world
origin = [20000, 20000]                 # x, z of the first scene; the others go east every `spacing` blocks
y = 100                                 # y of every scene's ground block
spacing = 40
clear = 12                              # blocks of air cleared on each side of the row (and 10 below, 30 above)
clear_below = 10                        # blocks of air cleared below the scenes' ground
clear_above = 30                        # and above it (for tall trees: up to the top of the world)
height = 128                            # the dimension's world height
biome = 1                               # optional: biome id stored in the cleared columns (grass colour)
view_distance = 1                       # client render distance (0 far .. 3 tiny)
join_wait = 20                          # seconds after the client joined before the first shot

[gallery]                               # attributes of the <gallery> tag
mode = "packed"
heights = "220px"

[image]
screen = "1280x720"                     # the virtual screen (the client's window)
crop = "640x360+320+180"                # crop of the screenshot (default: the middle of the 854x480 game window,
                                        # which sits centred on the screen at 213, 120); an entry may set its own
size = "640x360"                        # then scaled to this

[defaults]                              # keys every entry gets unless it sets them
ground = "AetherBlocks.Grass"           # top layer of the platform
base = "AetherBlocks.Dirt"              # the layer under it (optional)
floor = 2                               # platform radius: 2 = 5x5; -1 = no platform
camera = { target = [0, 1.4, 0], dist = 3.4, height = 0.9, angle = 20 }

[[entry]]
id = "skybell"                          # unique; --only uses it
name = "Skybell"                        # caption (bold) and image name
link = "Skybell"                        # optional: the caption links to this page
text = "Flower of the Sky Shallows."    # one line after the name
place = [ ... ]                         # see below
camera = { dist = 6 }                   # merged over the default camera
wait = 8                                # seconds before the first screenshot (12 more for the first entry)
```

Coordinates in an entry are relative to its anchor: `[0, 0, 0]` is the middle of the platform's ground layer, so
plants go at `y = 1`; +x is east, +z south.

`place` ops, run in order (later ops overwrite earlier ones):

| Op | |
|---|---|
| `{ block = "B", at = [x, y, z] }` | one block |
| `{ block = "B", from = [x, y, z], to = [x, y, z] }` | fill a box |
| `{ column = ["B1", "B2", ...], at = [x, y, z] }` | blocks stacked upwards from `at` (tall plants, bushes) |
| `{ gen = "Class", at = [x, y, z], seed = 1, args = [..], method = "name" }` | run a world generator at `at`: the class (a mod class by its simple name, or a full name) is constructed with the int `args` (`boolean` parameters take 0/1); a `WorldGenerator` is run with `generate(world, random, x, y, z)`, any other class through its method with the parameters `(World, Random, int, int, int)` (static or not; `method` picks one by name; `args` no constructor takes go to a static method's further int/boolean parameters, as `AetherTrees.crystalIsle(world, random, x, y, z, variant)`). The Random is seeded with `seed`: change it for another tree shape |

Blocks are placed without block updates, so a plant stays even where it could not be planted, and the order does not
matter; add `notify = true` to an op to place it as the game would (neighbours updated). `B` is `ID` or `ID:META`, with
`ID` a number (`9` still water, `60:7` wet farmland) or a static field of a mod class holding a `Block` or an int:
`AetherBlocks.Grass:1` (Enchanted Aether Grass), `mod_Aether.idBlockAetherPlant:2`. Field names come from the mod's
source; mod classes are not obfuscated.

Camera: the player's eyes are at `target` (relative to the anchor, block centre at x/z + 0.5) moved `dist` blocks
out horizontally and `height` up, at `angle` degrees: 0 puts the camera south of the target looking north, 90 east
looking west. It looks at the target; `pitch` overrides the vertical angle. The field of view is the game's default
(70); the shot is cropped and scaled as in `[image]`.

## Adding entries

1. Add an `[[entry]]` to the spec (or a new spec file for a new page). Get block ids, metadata and generator classes
   from the mod's source (Aether: `AetherBlocks`, `mod_Aether.idBlock*`, the `AetherGen*` classes).
2. Shoot only it: `gallery.py SPEC --server-release ... --only <id> --keep`, look at the image in `files/`, adjust the
   camera (`dist`, `height`, `angle`, `target`) and `--only` again (delete the kept work dir first).
3. When the images are right: `gallery.py SPEC --server-release ... --page-only --push` (or a full run with `--push`).

The server release must contain the content: a new block or generator needs a release (or test build of the server
dir and client pack) with it. Plants that grow by random ticks may grow while the gallery is shot (a few minutes);
place them on ground they cannot grow on when that matters.

## Requirements

- Python 3.11+ (tomllib), ImageMagick 7 (`magick`), Xvfb with GLX (`xorg-server-xvfb`; Mesa software GL), `curl`.
- Java 8 (`/usr/lib/jvm/java-8-openjdk`, or `$JAVA8`) for the server and client; a JDK 11+ `javac` (or `$JAVAC`).
- tc-mp-port with its toolchain generated (`dl/`, `an/server_reobf.tsv`, `tools/bin/Remap2.class`,
  `build/lib/server-all-mcp.jar`: its `tools/build.sh` once).
- `$E0_CACHE` with `minecraft-1.2.5-client.jar` and `forge-1.2.5-3.4.9.171-client.zip` (`assemble.py fetch`).
- About 100 MB free in the work dir; 2 GB heap each for the server and the client.
- No X server, xdotool or root needed: the client runs on its own Xvfb display; LWJGL's call to `xrandr` gets a stub.
