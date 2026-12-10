#!/bin/sh
# Rebuild all images and image-related wiki content.
#   TC_ZIP_DIR: directory with the extracted original ThaumCraft2.1.6d.zip (thaumcraft/resources/...)
#   TC_SRC:     decompiled port source root (common/, client/)
#   PY:         python with Pillow
set -e
cd "$(dirname "$0")/../.."
: "${TC_ZIP_DIR:?}" "${TC_SRC:?}" "${PY:=python3}"
mkdir -p files pages/MediaWiki
TC_SRC="$TC_SRC" "$PY" tools/tc2/extract_icons.py "$TC_ZIP_DIR" files
# block renders; an item icon of the same name wins (e.g. Arcane Seal)
tmp=$(mktemp -d)
"$PY" tools/tc2/render_blocks.py "$TC_ZIP_DIR" tools/tc2/models "$tmp" 128
"$PY" - "$tmp" <<'PYEOF'
import json, shutil, sys
from pathlib import Path
tmp, icons = Path(sys.argv[1]), set(json.load(open("files/icons.json")))
for f in tmp.glob("*.png"):
    if f.stem.replace("-", ":") not in icons and f.stem not in icons:
        shutil.copy(f, Path("files") / f.name)
for j in ("blockmodels.json", "textures.json"):
    shutil.copy(tmp / j, Path("files") / j)
PYEOF
rm -rf "$tmp"
# viewer data: models page + textures as File:TC2 <name>
{ cat files/blockmodels.json; echo; } > pages/MediaWiki/BlockModels.json.wiki
for t in $("$PY" -c 'import json;print(" ".join(json.load(open("files/textures.json"))))') guiscrollinf.png guiscrollinfdark.png guiscrollcraft.png guiscrollench.png; do
  cp "$TC_ZIP_DIR/thaumcraft/resources/$t" "files/TC2 $t"
done
mv files/icons.json tools/tc2/data/icons.json
rm -f files/blockmodels.json files/textures.json
"$PY" tools/tc2/add_images.py
