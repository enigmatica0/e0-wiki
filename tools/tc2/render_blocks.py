#!/usr/bin/env python3
"""Render isometric block icons (Minecraft Wiki style) from JSON box models.

Model format (tools/tc2/models/*.json, one object per block, keyed by in-game name):
  {"Crucible": {"boxes": [BOX, ...]}}
Coordinates are in pixels of a 16-pixel block: x east, y up, z south; [0,0,0] is the
bottom north-west corner, [16,16,16] the opposite corner.

BOX, atlas-textured (how Block.renderStandardBlock textures a block with setBlockBounds):
  {"from": [x1,y1,z1], "to": [x2,y2,z2],
   "faces": {"down": T, "up": T, "north": T, "south": T, "west": T, "east": T}}
  T = index into the 16x16 grid of thaumcraft/resources/blocks.png (or {"sheet": "items",
  "index": N}); a face may be omitted (not drawn). Each face samples the part of the tile
  that matches its position in the block, exactly like the game.

BOX, entity-model-textured (ModelRenderer.addBox, for TileEntitySpecialRenderer models):
  {"from": [...], "to": [...], "texture": "Bellows.png", "texsize": [64, 32], "uv": [u, v]}
  Faces use Minecraft's standard box unwrap starting at texture offset (u, v), box size
  (dx, dy, dz) = to - from.

Optional per box: "shade": false (no face shading, e.g. for glowing parts);
"tint": "RRGGBB" (colour multiplier, e.g. foliage colour 48B518 for grey leaf textures).

usage: render_blocks.py <thaumcraft zip dir> <models dir> <out dir> [size]
requires Pillow
"""
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

RES = Path(sys.argv[1]) / "thaumcraft/resources"
MODELS = Path(sys.argv[2])
OUT = Path(sys.argv[3])
SIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 128
OUT.mkdir(parents=True, exist_ok=True)
SS = 4  # supersampling for clean edges; textures stay nearest-neighbour
_tex = {}


def texture(name):
    if name not in _tex:
        _tex[name] = Image.open(RES / name).convert("RGBA")
    return _tex[name]


# Isometric camera: looking from south-east, above (shows up, south, east faces).
YAW, PITCH = math.radians(45), math.radians(30)


def project(p):
    x, y, z = p[0] - 8, p[1] - 8, p[2] - 8
    # rotate around Y by yaw, then tilt
    xr = x * math.cos(YAW) - z * math.sin(YAW)
    zr = x * math.sin(YAW) + z * math.cos(YAW)
    sx = xr
    sy = -(y * math.cos(PITCH) - zr * math.sin(PITCH))
    depth = zr * math.cos(PITCH) + y * math.sin(PITCH)  # bigger = nearer camera
    return sx, sy, depth


# face corners (in order: top-left, top-right, bottom-right, bottom-left as seen on the texture)
def face_quad(f, t, face):
    x1, y1, z1 = f
    x2, y2, z2 = t
    return {
        "up":    [(x1, y2, z1), (x2, y2, z1), (x2, y2, z2), (x1, y2, z2)],
        "down":  [(x1, y1, z2), (x2, y1, z2), (x2, y1, z1), (x1, y1, z1)],
        "north": [(x2, y2, z1), (x1, y2, z1), (x1, y1, z1), (x2, y1, z1)],
        "south": [(x1, y2, z2), (x2, y2, z2), (x2, y1, z2), (x1, y1, z2)],
        "west":  [(x1, y2, z1), (x1, y2, z2), (x1, y1, z2), (x1, y1, z1)],
        "east":  [(x2, y2, z2), (x2, y2, z1), (x2, y1, z1), (x2, y1, z2)],
    }[face]


NORMALS = {"up": (0, 1, 0), "down": (0, -1, 0), "north": (0, 0, -1), "south": (0, 0, 1),
           "west": (-1, 0, 0), "east": (1, 0, 0)}
SHADE = {"up": 1.0, "down": 0.5, "north": 0.8, "south": 0.8, "west": 0.6, "east": 0.6}


def atlas_uv(face, f, t, ref):
    """Pixel rect on the sheet for a block face, cropped by bounds like RenderBlocks does."""
    sheet, idx = ("blocks.png", ref) if isinstance(ref, int) else (ref["sheet"] + ".png", ref["index"])
    ox, oy = idx % 16 * 16, idx // 16 * 16
    x1, y1, z1 = f
    x2, y2, z2 = t
    u1, u2, v1, v2 = {
        "up": (x1, x2, z1, z2), "down": (x1, x2, 16 - z2, 16 - z1),
        "north": (16 - x2, 16 - x1, 16 - y2, 16 - y1), "south": (x1, x2, 16 - y2, 16 - y1),
        "west": (z1, z2, 16 - y2, 16 - y1), "east": (16 - z2, 16 - z1, 16 - y2, 16 - y1),
    }[face]
    return sheet, (ox + u1, oy + v1, ox + u2, oy + v2)


def model_uv(face, f, t, box):
    u, v = box["uv"]
    dx, dy, dz = (abs(t[i] - f[i]) for i in range(3))
    # ModelBox standard unwrap (as seen from outside the box)
    rects = {
        "up":    (u + dz, v, u + dz + dx, v + dz),
        "down":  (u + dz + dx, v, u + dz + 2 * dx, v + dz),
        "north": (u + dz, v + dz, u + dz + dx, v + dz + dy),
        "east":  (u, v + dz, u + dz, v + dz + dy),
        "south": (u + 2 * dz + dx, v + dz, u + 2 * dz + 2 * dx, v + dz + dy),
        "west":  (u + dz + dx, v + dz, u + 2 * dz + dx, v + dz + dy),
    }
    # UVs are in the model's declared texture size; the image may be larger or smaller
    sw, sh = texture(box["texture"]).size
    tw, th = box.get("texsize", [64, 32])
    r = rects[face]
    return box["texture"], (r[0] * sw / tw, r[1] * sh / th, r[2] * sw / tw, r[3] * sh / th)


def render(model, size):
    S = size * SS
    scale = S / (16 * 1.75)
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    faces = []
    for box in model["boxes"]:
        f, t = box["from"], box["to"]
        for face in NORMALS:
            if "faces" in box:
                if box["faces"].get(face) is None:
                    continue
                src = atlas_uv(face, f, t, box["faces"][face])
            else:
                src = model_uv(face, f, t, box)
            quad = face_quad(f, t, face)
            n = NORMALS[face]
            nview = project((n[0] + 8, n[1] + 8, n[2] + 8))[2]
            if nview <= 0:  # back face
                continue
            pts = [project(p) for p in quad]
            depth = sum(p[2] for p in pts) / 4
            tint = box.get("tint")
            rgb = tuple(int(tint[i:i + 2], 16) / 255 for i in (0, 2, 4)) if tint else (1, 1, 1)
            sh = SHADE[face] if box.get("shade", True) else 1.0
            faces.append((depth, pts, src, tuple(c * sh for c in rgb)))
    faces.sort(key=lambda x: x[0])
    for _, pts, (tex, rect), shade in faces:
        u1, v1, u2, v2 = rect
        if u2 == u1 or v2 == v1:
            continue
        img = texture(tex)
        # crop (handles mirrored rects) at high res for nearest sampling
        l, r = sorted((u1, u2))
        top, bot = sorted((v1, v2))
        tile = img.crop((int(l), int(top), int(math.ceil(r)), int(math.ceil(bot))))
        if u2 < u1:
            tile = tile.transpose(Image.FLIP_LEFT_RIGHT)
        if v2 < v1:
            tile = tile.transpose(Image.FLIP_TOP_BOTTOM)
        tw, th = tile.size
        tile = tile.resize((tw * 16, th * 16), Image.NEAREST)
        if shade != (1, 1, 1):
            r_, g_, b_, a_ = tile.split()
            r_, g_, b_ = (c.point(lambda q, k=k: int(q * k)) for c, k in zip((r_, g_, b_), shade))
            tile = Image.merge("RGBA", (r_, g_, b_, a_))
        W, H = tile.size
        dst = [(S / 2 + p[0] * scale, S / 2 + p[1] * scale) for p in pts]
        # affine map dest -> src from three corners (tl, tr, bl)
        (x0, y0), (x1, y1), (x3, y3) = dst[0], dst[1], dst[3]
        det = (x1 - x0) * (y3 - y0) - (x3 - x0) * (y1 - y0)
        if abs(det) < 1e-9:
            continue
        # solve for a,b,c,d,e,f: src = A*dst + c
        a = W * (y3 - y0) / det
        b = -W * (x3 - x0) / det
        d = -H * (y1 - y0) / det
        e = H * (x1 - x0) / det
        c = -(a * x0 + b * y0)
        f_ = -(d * x0 + e * y0)
        layer = tile.transform((S, S), Image.AFFINE, (a, b, c, d, e, f_), resample=Image.NEAREST)
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).polygon(dst, fill=255)
        layer.putalpha(ImageChops.multiply(layer.getchannel("A"), mask))
        canvas = Image.alpha_composite(canvas, layer)
    bbox = canvas.getbbox()
    return canvas.resize((size, size), Image.LANCZOS) if bbox else canvas.resize((size, size))


if __name__ == "__main__":
    allm = {}
    for f in sorted(MODELS.glob("*.json")):
        allm.update(json.load(open(f)))
    textures = {"blocks.png"}
    for name, model in allm.items():
        render(model, SIZE).save(OUT / (name.replace(":", "-").replace("/", "-") + ".png"))
        for box in model["boxes"]:
            if "texture" in box:
                textures.add(box["texture"])
            for ref in (box.get("faces") or {}).values():
                if isinstance(ref, dict):
                    textures.add(ref["sheet"] + ".png")
    json.dump(allm, open(OUT / "blockmodels.json", "w"), separators=(",", ":"))
    json.dump(sorted(textures), open(OUT / "textures.json", "w"))
    print(f"rendered {len(allm)} blocks", file=sys.stderr)
