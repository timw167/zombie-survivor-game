#!/usr/bin/env python3
"""
Kkrieger City v1 — OUR OWN procedural city assets.

Operator-recipe process (.kkrieger style): every asset is a tiny
seed + parameter recipe (JSON, <2 KB). This script deterministically
regenerates geometry + procedural materials from the recipe.
No image textures, no downloaded models, no third-party code.

Run headless:
  blender --background --factory-startup --python generate_city.py -- all
  blender --background --factory-startup --python generate_city.py -- library
  blender --background --factory-startup --python generate_city.py -- block
  blender --background --factory-startup --python generate_city.py -- determinism

Operator stack per building:
  footprint -> massing -> floors -> facade grid -> windows (lit/unlit)
  -> storefront / signage -> roof clutter -> props
"""
import bpy, bmesh, hashlib, json, math, os, random, sys
from mathutils import Vector, Euler

ROOT = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(ROOT, "assets")
RECIPES = os.path.join(ROOT, "recipes")
OUTPUT = os.path.join(ROOT, "output")
for d in (ASSETS, RECIPES, OUTPUT):
    os.makedirs(d, exist_ok=True)

# ---------------------------------------------------------------- materials
# name -> (base_rgb, roughness, metallic, emission_rgb_or_None, emission_strength)
MAT_DEFS = {
    "brick_red":    ((0.32, 0.13, 0.09), 0.9, 0.0, None, 0),
    "brick_brown":  ((0.28, 0.18, 0.12), 0.9, 0.0, None, 0),
    "stucco_cream": ((0.55, 0.48, 0.38), 0.85, 0.0, None, 0),
    "stucco_teal":  ((0.16, 0.35, 0.36), 0.85, 0.0, None, 0),
    "concrete":     ((0.38, 0.39, 0.40), 0.95, 0.0, None, 0),
    "concrete_dark":((0.20, 0.21, 0.23), 0.95, 0.0, None, 0),
    "tower_frame":  ((0.10, 0.12, 0.16), 0.6, 0.4, None, 0),
    "warehouse":    ((0.30, 0.33, 0.36), 0.8, 0.25, None, 0),
    "warehouse_rust":((0.36, 0.22, 0.14), 0.9, 0.1, None, 0),
    "roof_dark":    ((0.08, 0.08, 0.09), 1.0, 0.0, None, 0),
    "trim_white":   ((0.75, 0.74, 0.70), 0.7, 0.0, None, 0),
    "metal_grey":   ((0.45, 0.47, 0.50), 0.45, 0.8, None, 0),
    "metal_dark":   ((0.15, 0.16, 0.18), 0.5, 0.7, None, 0),
    "glass_dark":   ((0.05, 0.10, 0.16), 0.15, 0.6, None, 0),
    "glass_shop":   ((0.10, 0.22, 0.26), 0.12, 0.4, (0.20, 0.45, 0.50), 0.35),
    "win_warm":     ((0.10, 0.08, 0.04), 0.4, 0.0, (1.0, 0.62, 0.25), 2.2),
    "win_cool":     ((0.04, 0.07, 0.10), 0.4, 0.0, (0.55, 0.78, 1.0), 1.6),
    "win_dim":      ((0.09, 0.10, 0.11), 0.3, 0.3, (0.45, 0.42, 0.30), 0.25),
    "neon_pink":    ((0.10, 0.02, 0.05), 0.4, 0.0, (1.0, 0.15, 0.55), 4.0),
    "neon_cyan":    ((0.02, 0.08, 0.10), 0.4, 0.0, (0.10, 0.85, 1.0), 3.6),
    "neon_amber":   ((0.10, 0.06, 0.01), 0.4, 0.0, (1.0, 0.55, 0.10), 3.2),
    "sign_red":     ((0.25, 0.05, 0.04), 0.6, 0.0, (0.85, 0.12, 0.08), 0.9),
    "sign_teal":    ((0.03, 0.16, 0.17), 0.6, 0.0, (0.05, 0.65, 0.65), 0.9),
    "awning_red":   ((0.45, 0.10, 0.10), 0.85, 0.0, None, 0),
    "awning_green": ((0.10, 0.32, 0.20), 0.85, 0.0, None, 0),
    "lamp_head":    ((0.10, 0.08, 0.03), 0.4, 0.0, (1.0, 0.66, 0.28), 5.0),
    "light_red":    ((0.12, 0.01, 0.01), 0.4, 0.0, (1.0, 0.05, 0.03), 3.0),
    "light_amber":  ((0.12, 0.07, 0.01), 0.4, 0.0, (1.0, 0.55, 0.05), 0.6),
    "light_green":  ((0.01, 0.12, 0.03), 0.4, 0.0, (0.10, 1.0, 0.30), 0.6),
    "dumpster_green":((0.10, 0.28, 0.16), 0.8, 0.3, None, 0),
    "hazard_orange":((0.65, 0.28, 0.05), 0.8, 0.0, None, 0),
    "hazard_white": ((0.80, 0.80, 0.78), 0.8, 0.0, None, 0),
    "asphalt":      ((0.055, 0.055, 0.065), 0.55, 0.0, None, 0),
    "sidewalk":     ((0.30, 0.30, 0.31), 0.95, 0.0, None, 0),
    "paint_white":  ((0.72, 0.72, 0.70), 0.8, 0.0, None, 0),
    "paint_yellow": ((0.62, 0.45, 0.08), 0.8, 0.0, None, 0),
    "wood_pole":    ((0.23, 0.16, 0.10), 1.0, 0.0, None, 0),
    "billboard_ad": ((0.12, 0.10, 0.22), 0.6, 0.0, (0.35, 0.30, 0.85), 0.55),
    "billboard_ad2":((0.22, 0.08, 0.05), 0.6, 0.0, (0.90, 0.35, 0.12), 0.55),
    # motel / gas station / wrecked operator materials (v2)
    "motel_door":   ((0.16, 0.30, 0.34), 0.7, 0.1, None, 0),
    "motel_door2":  ((0.42, 0.16, 0.12), 0.7, 0.1, None, 0),
    "curtain":      ((0.52, 0.44, 0.34), 0.95, 0.0, (0.30, 0.22, 0.12), 0.18),
    "canopy":       ((0.62, 0.63, 0.60), 0.6, 0.2, None, 0),
    "fuel_stripe":  ((0.55, 0.16, 0.08), 0.6, 0.0, (0.80, 0.20, 0.06), 0.7),
    "pump_body":    ((0.58, 0.56, 0.52), 0.5, 0.3, None, 0),
    "pump_screen":  ((0.04, 0.10, 0.08), 0.3, 0.0, (0.25, 0.95, 0.55), 1.8),
    "price_panel":  ((0.08, 0.09, 0.12), 0.6, 0.0, None, 0),
    "car_red":      ((0.34, 0.07, 0.07), 0.35, 0.5, None, 0),
    "car_blue":     ((0.08, 0.16, 0.30), 0.35, 0.5, None, 0),
    "tyre":         ((0.03, 0.03, 0.03), 1.0, 0.0, None, 0),
    "soot_dark":    ((0.035, 0.033, 0.032), 1.0, 0.0, None, 0),
    "soot_mid":     ((0.10, 0.095, 0.09), 1.0, 0.0, None, 0),
    "board_wood":   ((0.36, 0.25, 0.14), 0.95, 0.0, None, 0),
    "rubble":       ((0.24, 0.23, 0.22), 1.0, 0.0, None, 0),
}
_mats = {}

def get_mat(name):
    if name in _mats:
        return _mats[name]
    rgb, rough, metal, emis, estr = MAT_DEFS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emis:
        for key in ("Emission Color", "Emission"):
            if key in bsdf.inputs:
                bsdf.inputs[key].default_value = (*emis, 1.0)
                break
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = estr
    _mats[name] = m
    return m

# ---------------------------------------------------------------- mesh builder
class Builder:
    """Accumulates boxes/cylinders/quads per material in local space,
    then emits ONE joined mesh object per material. Origin + yaw place
    the asset in the world. This is the geometry operator layer."""
    def __init__(self, name, origin=(0, 0, 0), yaw=0.0):
        self.name = name
        self.ox, self.oy, self.oz = origin
        self.yaw = yaw
        self.data = {}  # mat -> [verts, faces]

    def _pt(self, x, y, z):
        c, s = math.cos(self.yaw), math.sin(self.yaw)
        return (self.ox + x * c - y * s, self.oy + x * s + y * c, self.oz + z)

    def _add(self, mat, verts, faces):
        d = self.data.setdefault(mat, [[], []])
        base = len(d[0])
        d[0].extend(self._pt(*v) for v in verts)
        d[1].extend(tuple(base + i for i in f) for f in faces)

    def box(self, mat, cx, cy, cz, dx, dy, dz, rx=0.0, ry=0.0, rz=0.0):
        hx, hy, hz = dx / 2, dy / 2, dz / 2
        local = [(-hx,-hy,-hz),(hx,-hy,-hz),(hx,hy,-hz),(-hx,hy,-hz),
                 (-hx,-hy,hz),(hx,-hy,hz),(hx,hy,hz),(-hx,hy,hz)]
        e = Euler((rx, ry, rz))
        verts = []
        for v in local:
            p = Vector(v); p.rotate(e)
            verts.append((cx + p.x, cy + p.y, cz + p.z))
        faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
        self._add(mat, verts, faces)

    def cyl(self, mat, cx, cy, cz, r, h, seg=10, rx=0.0, ry=0.0):
        verts, faces = [], []
        e = Euler((rx, ry, 0.0))
        for zz in (-h/2, h/2):
            for i in range(seg):
                a = 2 * math.pi * i / seg
                p = Vector((r*math.cos(a), r*math.sin(a), zz)); p.rotate(e)
                verts.append((cx+p.x, cy+p.y, cz+p.z))
        for i in range(seg):
            j = (i+1) % seg
            faces.append((i, j, seg+j, seg+i))
        faces.append(tuple(reversed(range(seg))))
        faces.append(tuple(range(seg, 2*seg)))
        self._add(mat, verts, faces)

    def quad(self, mat, p1, p2, p3, p4):
        self._add(mat, [p1, p2, p3, p4], [(0, 1, 2, 3)])

    def prism_x(self, mat, cx, cy, cz, dx, dy, dz):
        """Sawtooth/wedge prism: ridge along X at back edge."""
        hx, hy = dx/2, dy/2
        verts = [(cx-hx,cy-hy,cz),(cx+hx,cy-hy,cz),(cx+hx,cy+hy,cz),(cx-hx,cy+hy,cz),
                 (cx-hx,cy+hy,cz+dz),(cx+hx,cy+hy,cz+dz)]
        faces = [(0,3,2,1),(0,1,5,4),(3,4,5,2),(0,4,3),(1,2,5)]
        self._add(mat, verts, faces)

    def window(self, mat, cx, cy, cz, w, h, facing):
        """Emissive/glass plane on a facade. facing: -Y front, +Y back, -X, +X."""
        hw, hh = w/2, h/2
        if facing == "-Y":
            self.quad(mat,(cx-hw,cy,cz-hh),(cx+hw,cy,cz-hh),(cx+hw,cy,cz+hh),(cx-hw,cy,cz+hh))
        elif facing == "+Y":
            self.quad(mat,(cx+hw,cy,cz-hh),(cx-hw,cy,cz-hh),(cx-hw,cy,cz+hh),(cx+hw,cy,cz+hh))
        elif facing == "-X":
            self.quad(mat,(cx,cy+hw,cz-hh),(cx,cy-hw,cz-hh),(cx,cy-hw,cz+hh),(cx,cy+hw,cz+hh))
        else:
            self.quad(mat,(cx,cy-hw,cz-hh),(cx,cy+hw,cz-hh),(cx,cy+hw,cz+hh),(cx,cy-hw,cz+hh))

    def build(self, collection=None):
        objs = []
        for mat, (verts, faces) in sorted(self.data.items()):
            me = bpy.data.meshes.new(f"{self.name}_{mat}")
            me.from_pydata(verts, [], faces)
            me.update()
            me.materials.append(get_mat(mat))
            ob = bpy.data.objects.new(f"{self.name}_{mat}", me)
            (collection or bpy.context.scene.collection).objects.link(ob)
            objs.append(ob)
        return objs

    def tri_count(self):
        return sum(len(f) - 2 for _, faces in self.data.values() for f in faces)

    def geometry_hash(self):
        h = hashlib.sha256()
        for mat in sorted(self.data):
            verts, faces = self.data[mat]
            h.update(mat.encode())
            for v in verts:
                h.update(("%.4f,%.4f,%.4f;" % v).encode())
            for f in faces:
                h.update(str(f).encode())
        return h.hexdigest()

def lit_mat(rng, lit_ratio):
    r = rng.random()
    if r < lit_ratio * 0.72:
        return "win_warm"
    if r < lit_ratio:
        return "win_cool"
    if r < lit_ratio + 0.18:
        return "win_dim"
    return "glass_dark"

def facade_windows(b, rng, W, D, floors, floor_h, z0, lit, cols=None,
                   win_w=1.1, win_h=1.5, sides=("-Y", "+Y", "-X", "+X"),
                   skip_front_ground=False):
    cols = cols or max(2, int(W // 2.4))
    side_cols = max(2, int(D // 2.4))
    for f in range(floors):
        cz = z0 + f * floor_h + floor_h * 0.55
        for facing in sides:
            if facing in ("-Y", "+Y"):
                n, span, fixed = cols, W, (-D/2 - 0.03 if facing == "-Y" else D/2 + 0.03)
            else:
                n, span, fixed = side_cols, D, (-W/2 - 0.03 if facing == "-X" else W/2 + 0.03)
            if skip_front_ground and f == 0 and facing == "-Y":
                continue
            for i in range(n):
                t = -span/2 + span * (i + 0.5) / n
                mat = lit_mat(rng, lit)
                if facing in ("-Y", "+Y"):
                    b.window(mat, t, fixed, cz, win_w, win_h, facing)
                else:
                    b.window(mat, fixed, t, cz, win_w, win_h, facing)

def roof_clutter(b, rng, W, D, z, n=3):
    for _ in range(n):
        x = rng.uniform(-W/2 + 1.5, W/2 - 1.5)
        y = rng.uniform(-D/2 + 1.5, D/2 - 1.5)
        b.box("metal_grey", x, y, z + 0.45, rng.uniform(0.9, 1.8),
              rng.uniform(0.9, 1.6), 0.9)
    b.cyl("metal_dark", rng.uniform(-W/3, W/3), rng.uniform(-D/3, D/3),
          z + 0.7, 0.28, 1.4, seg=8)

def parapet(b, W, D, z, mat="concrete", h=0.55, t=0.28):
    b.box(mat, 0, -D/2 + t/2, z + h/2, W, t, h)
    b.box(mat, 0,  D/2 - t/2, z + h/2, W, t, h)
    b.box(mat, -W/2 + t/2, 0, z + h/2, t, D, h)
    b.box(mat,  W/2 - t/2, 0, z + h/2, t, D, h)

def sign_bars(b, rng, cx, cy, cz, total_w, mat, facing="-Y", n=None):
    """Emissive bars suggesting lettering — no text geometry, no textures."""
    n = n or max(3, int(total_w // 1.1))
    x = cx - total_w/2
    for _ in range(n):
        w = rng.uniform(0.45, 0.85)
        if x + w > cx + total_w/2:
            break
        if facing == "-Y":
            b.box(mat, x + w/2, cy, cz, w, 0.10, rng.uniform(0.45, 0.7))
        else:
            b.box(mat, cx, x + w/2 - cx, cz, 0.10, w, rng.uniform(0.45, 0.7))
        x += w + rng.uniform(0.18, 0.4)

# ---------------------------------------------------------------- asset operators
def make_apartment(b, rng, p):
    W, D, floors = p["w"], p["d"], p["floors"]
    fh = 3.0; H = floors * fh
    body = rng.choice(["brick_red", "brick_brown", "stucco_cream"])
    b.box(body, 0, 0, H/2, W, D, H)
    b.box("concrete_dark", 0, 0, 0.35, W + 0.3, D + 0.3, 0.7)          # plinth
    b.box("trim_white", 0, 0, H - 0.25, W + 0.45, D + 0.45, 0.5)        # cornice
    b.box("roof_dark", 0, 0, H + 0.06, W - 0.4, D - 0.4, 0.12)
    parapet(b, W, D, H, mat=body)
    facade_windows(b, rng, W, D, floors, fh, 0.0, p["lit"], skip_front_ground=True)
    # balconies + AC units on the front
    cols = max(2, int(W // 2.4))
    for f in range(1, floors):
        for i in range(cols):
            x = -W/2 + W * (i + 0.5) / cols
            if rng.random() < 0.55:
                z = f * fh + 0.12
                b.box("concrete", x, -D/2 - 0.65, z, 2.0, 1.3, 0.16)
                b.box("metal_dark", x, -D/2 - 1.28, z + 0.5, 2.0, 0.07, 0.85)
                b.box("metal_dark", x - 0.97, -D/2 - 0.65, z + 0.5, 0.07, 1.3, 0.85)
                b.box("metal_dark", x + 0.97, -D/2 - 0.65, z + 0.5, 0.07, 1.3, 0.85)
            elif rng.random() < 0.6:
                b.box("metal_grey", x, -D/2 - 0.28, f*fh + 1.0, 0.85, 0.5, 0.65)
    # entrance
    b.box("glass_dark", 0, -D/2 - 0.06, 1.25, 1.8, 0.12, 2.5)
    b.box("concrete", 0, -D/2 - 0.8, 2.75, 3.0, 1.7, 0.18)
    b.box("lamp_head", 0, -D/2 - 0.35, 2.55, 0.5, 0.12, 0.12)
    for sx in (-1, 1):  # ground-floor front windows flanking door
        b.window(lit_mat(rng, p["lit"]), sx * W * 0.32, -D/2 - 0.03, 1.7, 1.4, 1.6, "-Y")
    roof_clutter(b, rng, W, D, H + 0.1, n=3)
    if rng.random() < 0.7:  # rooftop water tank silhouette
        x = rng.uniform(-W/4, W/4)
        b.cyl("wood_pole", x, D/4, H + 1.6, 1.05, 2.2, seg=10)
        b.cyl("roof_dark", x, D/4, H + 2.95, 1.18, 0.5, seg=10)
    return H

def make_store(b, rng, p):
    W, D, H = p["w"], p["d"], p["h"]
    body = rng.choice(["stucco_cream", "stucco_teal", "brick_brown"])
    b.box(body, 0, 0, H/2, W, D, H)
    b.box("roof_dark", 0, 0, H + 0.06, W - 0.3, D - 0.3, 0.12)
    parapet(b, W, D, H, mat=body, h=0.7)
    # sign band + lettering bars
    sign_mat = rng.choice(["sign_red", "sign_teal"])
    neon = rng.choice(["neon_pink", "neon_cyan", "neon_amber"])
    b.box(sign_mat, 0, -D/2 - 0.22, H - 0.85, W * 0.92, 0.4, 1.25)
    sign_bars(b, rng, 0, -D/2 - 0.48, H - 0.85, W * 0.78, neon)
    # storefront glass + mullions + door
    shop_w = W * 0.86
    b.box("glass_shop", 0, -D/2 - 0.05, 1.55, shop_w, 0.1, 2.9)
    n = max(3, int(shop_w // 1.8))
    for i in range(n + 1):
        x = -shop_w/2 + shop_w * i / n
        b.box("metal_dark", x, -D/2 - 0.12, 1.55, 0.14, 0.14, 3.0)
    b.box("metal_dark", shop_w * 0.32, -D/2 - 0.14, 1.3, 1.1, 0.1, 2.6)
    # striped awning (alternating operator segments)
    awn = rng.choice(["awning_red", "awning_green"])
    segs = 8
    for i in range(segs):
        x = -shop_w/2 + shop_w * (i + 0.5) / segs
        b.box(awn if i % 2 == 0 else "trim_white", x, -D/2 - 0.95, 3.35,
              shop_w / segs, 2.0, 0.09, rx=math.radians(28))
    # upper/side small windows
    facade_windows(b, rng, W, D, 1, 2.2, H - 2.6, p["lit"],
                   sides=("+Y", "-X", "+X"), win_w=0.95, win_h=1.1)
    roof_clutter(b, rng, W, D, H + 0.1, n=2)
    return H

def make_office_tower(b, rng, p):
    W, D, floors = p["w"], p["d"], p["floors"]
    fh = 3.4; H = floors * fh
    b.box("tower_frame", 0, 0, H/2, W, D, H)
    b.box("concrete_dark", 0, 0, 0.3, W + 0.6, D + 0.6, 0.6)
    # curtain wall: dense window grid, mullions are the dark frame showing through
    facade_windows(b, rng, W, D, floors, fh, 0.4, p["lit"],
                   cols=max(4, int(W // 1.9)), win_w=1.45, win_h=2.3)
    for f in range(floors + 1):  # floor slab lines
        b.box("metal_dark", 0, 0, 0.4 + f * fh, W + 0.16, D + 0.16, 0.18)
    # crown + antenna + beacon
    b.box("tower_frame", 0, 0, H + 1.1, W * 0.55, D * 0.55, 2.2)
    b.box(rng.choice(["neon_cyan", "neon_pink"]), 0, -D * 0.28, H + 1.5, W * 0.4, 0.15, 0.5)
    b.cyl("metal_grey", 0, 0, H + 5.2, 0.09, 6.0, seg=6)
    b.cyl("light_red", 0, 0, H + 8.3, 0.22, 0.3, seg=8)
    # lobby
    b.box("glass_shop", 0, -D/2 - 0.08, 1.9, W * 0.55, 0.16, 3.6)
    b.box("concrete", 0, -D/2 - 1.4, 4.0, W * 0.7, 3.0, 0.25)
    roof_clutter(b, rng, W * 0.8, D * 0.8, H + 0.1, n=2)
    return H

def make_warehouse(b, rng, p):
    W, D, H = p["w"], p["d"], p["h"]
    body = rng.choice(["warehouse", "warehouse_rust"])
    b.box(body, 0, 0, H/2, W, D, H)
    # pilasters (corrugation suggestion)
    n = max(4, int(W // 2.6))
    for i in range(n + 1):
        x = -W/2 + W * i / n
        b.box("metal_dark", x, -D/2 - 0.09, H/2, 0.35, 0.18, H)
        b.box("metal_dark", x,  D/2 + 0.09, H/2, 0.35, 0.18, H)
    # sawtooth roof with skylight glass
    teeth = 3
    for i in range(teeth):
        y = -D/2 + D * (i + 0.5) / teeth
        b.prism_x("roof_dark", 0, y, H, W - 0.4, D / teeth, 1.7)
        b.quad("glass_shop",
               (-W/2 + 0.2, y - D/(2*teeth), H + 0.03), (W/2 - 0.2, y - D/(2*teeth), H + 0.03),
               (W/2 - 0.2, y + D/(2*teeth), H + 1.73), (-W/2 + 0.2, y + D/(2*teeth), H + 1.73))
    # loading door (segmented) + dock
    door_w = 4.6
    for i in range(5):
        b.box("metal_grey", -W * 0.22, -D/2 - 0.07, 0.55 + i * 0.85, door_w, 0.14, 0.78)
    b.box("concrete", -W * 0.22, -D/2 - 1.1, 0.45, door_w + 1.6, 2.2, 0.9)
    # personnel door + high windows + sign
    b.box("metal_dark", W * 0.30, -D/2 - 0.07, 1.25, 1.15, 0.14, 2.5)
    for i in range(max(3, int(W // 3.4))):
        x = -W/2 + W * (i + 0.5) / max(3, int(W // 3.4))
        b.window(lit_mat(rng, p["lit"]), x, -D/2 - 0.04, H - 1.4, 1.7, 1.0, "-Y")
    b.box("sign_teal", W * 0.22, -D/2 - 0.2, H - 0.65, W * 0.42, 0.35, 1.0)
    sign_bars(b, rng, W * 0.22, -D/2 - 0.44, H - 0.65, W * 0.34, "neon_amber")
    for i in range(3):  # roof vents
        b.cyl("metal_grey", rng.uniform(-W/3, W/3), rng.uniform(-D/3, D/3),
              H + 1.9, 0.42, 1.1, seg=8)
    return H + 1.7

def make_diner(b, rng, p):
    W, D, H = p["w"], p["d"], p["h"]
    b.box("stucco_cream", 0, 0, H/2, W, D, H)
    b.cyl("stucco_cream", W/2, -D/2, H/2, 2.0, H, seg=12)  # rounded corner
    b.box("roof_dark", 0, 0, H + 0.18, W + 0.7, D + 0.7, 0.36)
    # neon band stripes wrapping front + side
    neon = rng.choice(["neon_pink", "neon_cyan"])
    for z, mat in ((H - 0.55, neon), (H - 1.05, "neon_amber")):
        b.box(mat, 0, -D/2 - 0.09, z, W, 0.16, 0.22)
        b.box(mat, W/2 + 0.09, 0, z, 0.16, D, 0.22)
    # wraparound windows
    b.box("glass_shop", -0.6, -D/2 - 0.05, 1.75, W * 0.78, 0.1, 2.3)
    b.box("glass_shop", W/2 + 0.05, 0.6, 1.75, 0.1, D * 0.62, 2.3)
    for i in range(7):
        x = -W * 0.45 + i * W * 0.13
        b.box("metal_dark", x, -D/2 - 0.12, 1.75, 0.13, 0.13, 2.4)
    b.box("metal_dark", W * 0.34, -D/2 - 0.13, 1.35, 1.15, 0.1, 2.7)  # door
    # roof sign on pole: panel + lettering bars + arrow
    sx = -W * 0.30
    b.cyl("metal_dark", sx, -D/2 + 0.8, H + 2.2, 0.14, 4.4, seg=8)
    b.box("sign_red", sx, -D/2 + 0.8, H + 4.6, 5.4, 0.35, 1.9)
    sign_bars(b, rng, sx, -D/2 + 0.55, H + 4.85, 4.6, neon)
    sign_bars(b, rng, sx, -D/2 + 0.55, H + 4.15, 3.6, "neon_amber")
    roof_clutter(b, rng, W * 0.7, D * 0.7, H + 0.36, n=2)
    return H

# ---- props ----
def make_streetlamp(b, rng, p):
    h = p.get("h", 6.0)
    b.cyl("metal_dark", 0, 0, h/2, 0.11, h, seg=8)
    b.cyl("metal_dark", 0, -0.85, h - 0.15, 0.08, 1.9, seg=8, rx=math.radians(90))
    b.box("metal_dark", 0, -1.75, h - 0.05, 0.42, 0.95, 0.18)
    b.box("lamp_head", 0, -1.75, h - 0.17, 0.34, 0.8, 0.08)
    b.cyl("concrete", 0, 0, 0.25, 0.32, 0.5, seg=8)
    return h

def make_traffic_light(b, rng, p):
    h = 4.6
    b.cyl("metal_dark", 0, 0, h/2, 0.10, h, seg=8)
    b.box("metal_dark", 0, -0.22, h - 0.75, 0.55, 0.42, 1.55)
    for i, mat in enumerate(("light_red", "light_amber", "light_green")):
        b.cyl(mat, 0, -0.46, h - 0.28 - i * 0.48, 0.16, 0.08, seg=10, rx=math.radians(90))
    return h

def make_dumpster(b, rng, p):
    W, D, H = 2.3, 1.25, 1.35
    b.box("dumpster_green", 0, 0, H/2 + 0.18, W, D, H)
    b.box("metal_dark", 0, 0.06, H + 0.30, W + 0.08, D * 0.55, 0.1, rx=math.radians(-7))
    b.box("metal_dark", 0, -D * 0.28, H + 0.26, W + 0.08, D * 0.45, 0.1, rx=math.radians(4))
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("metal_dark", sx * (W/2 - 0.3), sy * (D/2 - 0.22), 0.16, 0.16, 0.1,
                  seg=8, ry=math.radians(90))
    return H

def make_barricade(b, rng, p):
    W = 2.4
    for i in range(6):
        x = -W/2 + W * (i + 0.5) / 6
        b.box("hazard_orange" if i % 2 == 0 else "hazard_white",
              x, 0, 0.95, W/6, 0.09, 0.42)
    for sx in (-1, 1):
        b.box("metal_dark", sx * (W/2 - 0.25), 0, 0.45, 0.1, 0.1, 1.0, ry=sx * 0.22)
        b.box("metal_dark", sx * (W/2 - 0.25), 0, 0.45, 0.1, 0.1, 1.0, rx=0.30)
        b.box("concrete", sx * (W/2 - 0.25), 0, 0.09, 0.7, 0.55, 0.18)
    b.box("light_amber", 0, 0, 1.32, 0.22, 0.14, 0.22)
    return 1.4

def make_billboard(b, rng, p):
    W, H = p.get("w", 9.0), 3.4
    for sx in (-1, 1):
        b.cyl("metal_dark", sx * W * 0.32, 0, 3.0, 0.20, 6.0, seg=8)
    b.box("metal_dark", 0, 0, 6.0 + H/2, W + 0.3, 0.28, H + 0.3)
    ad = rng.choice(["billboard_ad", "billboard_ad2"])
    b.box(ad, 0, -0.20, 6.0 + H/2, W, 0.1, H)
    sign_bars(b, rng, -W * 0.12, -0.30, 6.0 + H * 0.68, W * 0.62,
              rng.choice(["neon_cyan", "neon_pink", "neon_amber"]))
    b.box("trim_white", W * 0.30, -0.30, 6.0 + H * 0.34, W * 0.28, 0.08, H * 0.34)
    for i in range(4):  # floodlight bar
        x = -W/2 + W * (i + 0.5) / 4
        b.box("lamp_head", x, -0.75, 5.85, 0.3, 0.3, 0.16)
    return 6.0 + H

def make_power_pole(b, rng, p):
    h = 9.0
    b.cyl("wood_pole", 0, 0, h/2, 0.17, h, seg=8)
    for z, w in ((h - 0.5, 2.6), (h - 1.5, 2.1)):
        b.box("wood_pole", 0, 0, z, w, 0.14, 0.16)
        for sx in (-1, 1):
            b.cyl("glass_dark", sx * (w/2 - 0.25), 0, z + 0.22, 0.09, 0.28, seg=6)
    b.cyl("metal_grey", 0.45, 0, h - 2.6, 0.42, 1.1, seg=10)  # transformer can
    return h

def _car(b, rng, cx, cy, mat, yaw=0.0):
    """Simple boxy parked car (motel parking / forecourt dressing)."""
    c, s = math.cos(yaw), math.sin(yaw)
    def P(x, y):
        return (cx + x * c - y * s, cy + x * s + y * c)
    x, y = P(0, 0)
    b.box(mat, x, y, 0.55, 4.2, 1.8, 0.75, rz=yaw)
    x, y = P(-0.2, 0)
    b.box("glass_dark", x, y, 1.18, 2.1, 1.65, 0.62, rz=yaw)
    for dx in (-1.45, 1.45):
        for dy in (-0.82, 0.82):
            x, y = P(dx, dy)
            b.cyl("tyre", x, y, 0.34, 0.34, 0.22, seg=10, rx=math.radians(90))
    x, y = P(2.12, 0)
    b.box("lamp_head", x, y, 0.62, 0.06, 1.3, 0.22, rz=yaw)

def make_motel(b, rng, p):
    """Two-storey motel: exterior balcony walkway + railing, row of numbered
    doors, lit/curtained/broken room windows, tall neon pole sign with a
    VACANCY row, parking strip with cars. Front faces -Y."""
    W, D, rooms = p["w"], p["d"], p.get("rooms", 8)
    fh = 2.9; H = 2 * fh
    body = rng.choice(["stucco_cream", "stucco_teal", "brick_brown"])
    door_mat = rng.choice(["motel_door", "motel_door2"])
    neon = rng.choice(["neon_pink", "neon_cyan", "neon_amber"])
    b.box(body, 0, 0, H/2, W, D, H)
    b.box("concrete_dark", 0, 0, 0.3, W + 0.3, D + 0.3, 0.6)            # plinth
    b.box("trim_white", 0, 0, H - 0.2, W + 0.5, D + 0.5, 0.42)          # cornice
    b.box("roof_dark", 0, 0, H + 0.06, W - 0.3, D - 0.3, 0.12)
    parapet(b, W, D, H, mat=body)
    # balcony walkway slab + railing + support posts (upper floor, front)
    balc_y = -D/2 - 0.85
    b.box("concrete", 0, balc_y, fh - 0.08, W, 1.7, 0.18)
    b.box("metal_dark", 0, balc_y - 0.82, fh + 0.95, W, 0.07, 0.09)     # top rail
    b.box("metal_dark", 0, balc_y - 0.82, fh + 0.5, W, 0.05, 0.06)      # mid rail
    npost = max(6, int(W // 1.1))
    for i in range(npost + 1):
        x = -W/2 + W * i / npost
        b.box("metal_dark", x, balc_y - 0.82, fh + 0.48, 0.06, 0.06, 0.96)
    for i in range(max(3, int(W // 4.4)) + 1):                          # slab posts
        x = -W/2 + 0.4 + (W - 0.8) * i / max(3, int(W // 4.4))
        b.box("metal_grey", x, balc_y - 0.72, fh/2, 0.14, 0.14, fh)
    # ground walkway canopy strip
    b.box("concrete", 0, -D/2 - 0.55, 2.62, W, 1.1, 0.12)
    # rooms: numbered door + window with seeded state, both floors
    lit = p.get("lit", 0.4)
    for f in range(2):
        z0 = f * fh
        for i in range(rooms):
            x = -W/2 + W * (i + 0.5) / rooms
            dx = x - W / rooms * 0.22
            b.box(door_mat, dx, -D/2 - 0.05, z0 + 1.1, 0.95, 0.1, 2.2)  # door
            b.box("trim_white", dx, -D/2 - 0.12, z0 + 1.95, 0.34, 0.05, 0.24)  # number plate
            b.box("metal_grey", dx + 0.34, -D/2 - 0.13, z0 + 1.05, 0.09, 0.06, 0.09)  # knob
            wx = x + W / rooms * 0.24
            r = rng.random()
            if r < lit * 0.55:
                wmat = "win_warm"
            elif r < lit * 0.55 + 0.22:
                wmat = "curtain"
            elif r < lit * 0.55 + 0.38:
                wmat = "glass_dark"                                     # broken/dark
            else:
                wmat = "win_dim"
            b.window(wmat, wx, -D/2 - 0.04, z0 + 1.62, 1.25, 1.35, "-Y")
            b.box("trim_white", wx, -D/2 - 0.07, z0 + 0.9, 1.4, 0.14, 0.1)  # sill
            if wmat == "glass_dark" and rng.random() < 0.6:             # boarded pane
                b.box("board_wood", wx, -D/2 - 0.1, z0 + 1.62, 1.3, 0.06, 0.3,
                      rz=rng.uniform(-0.16, 0.16))
            if rng.random() < 0.5:                                      # wall AC unit
                b.box("metal_grey", wx, -D/2 - 0.24, z0 + 0.55, 0.8, 0.42, 0.55)
    # side/back windows
    facade_windows(b, rng, W, D, 2, fh, 0.0, lit, sides=("+Y", "-X", "+X"))
    # exterior stair at the east end up to the balcony
    sx = W/2 - 0.9
    for i in range(8):
        b.box("concrete", sx, -D/2 - 2.6 + i * 0.34, 0.2 + i * 0.35, 1.5, 0.36, 0.14)
    b.box("metal_dark", sx + 0.78, -D/2 - 1.5, 2.2, 0.07, 3.0, 0.07, rx=math.radians(-46))
    # office door + small lobby glass at west end
    b.box("glass_shop", -W/2 + 1.4, -D/2 - 0.06, 1.35, 2.2, 0.12, 2.5)
    b.box(neon, -W/2 + 1.4, -D/2 - 0.14, 2.85, 2.4, 0.1, 0.3)
    # tall neon pole sign: name bars + VACANCY row + arrow
    px = -W/2 - 2.6
    b.cyl("metal_dark", px, -D/2 - 3.4, 4.4, 0.17, 8.8, seg=8)
    b.box("price_panel", px, -D/2 - 3.4, 8.1, 4.6, 0.34, 2.5)
    sign_bars(b, rng, px, -D/2 - 3.62, 8.62, 3.9, neon)
    sign_bars(b, rng, px, -D/2 - 3.62, 7.72, 3.1, "neon_amber")         # VACANCY
    b.box(neon, px + 1.9, -D/2 - 3.62, 6.62, 1.1, 0.12, 0.3)            # arrow shaft
    b.box(neon, px + 2.55, -D/2 - 3.62, 6.62, 0.5, 0.12, 0.62, rz=0.0)
    # parking strip: asphalt, stall lines, seeded cars
    b.box("asphalt", 0, -D/2 - 4.6, 0.04, W + 3, 6.4, 0.08)
    stalls = max(4, int(W // 2.9))
    for i in range(stalls + 1):
        x = -W/2 + W * i / stalls
        b.box("paint_white", x, -D/2 - 4.4, 0.1, 0.14, 5.2, 0.03)
    car_mats = ["car_red", "car_blue", "metal_grey"]
    for i in range(stalls):
        if rng.random() < 0.42:
            x = -W/2 + W * (i + 0.5) / stalls
            _car(b, rng, x, -D/2 - 4.3, rng.choice(car_mats),
                 yaw=math.radians(90 + rng.uniform(-4, 4)))
    roof_clutter(b, rng, W, D, H + 0.1, n=2)
    return H

def make_gas_station(b, rng, p):
    """Gas station: canopy on pillars with under-canopy light panels, pump
    row, kiosk/storefront, tall price totem, painted forecourt. Front -Y."""
    W, D = p["w"], p["d"]
    pumps = p.get("pumps", 4)
    stripe = rng.choice(["fuel_stripe", "sign_teal", "neon_amber"])
    neon = rng.choice(["neon_cyan", "neon_amber", "neon_pink"])
    # forecourt slab + painted markings
    b.box("concrete", 0, 0, 0.05, W + 2, D + 2, 0.1)
    b.box("asphalt", 0, -D/2 + 1.2, 0.11, W + 2, 2.6, 0.04)
    for i in range(5):                                                  # lane lines
        x = -W/2 + W * i / 4
        b.box("paint_yellow", x, -D/2 + 3.4, 0.12, 0.16, 4.6, 0.03)
    b.box("paint_white", 0, -D/2 + 5.9, 0.12, W * 0.8, 0.18, 0.03)
    # kiosk / storefront at the back of the lot
    kw, kd, kh = W * 0.62, 5.5, 3.7
    ky = D/2 - kd/2 - 0.4
    body = rng.choice(["stucco_cream", "stucco_teal", "concrete"])
    b.box(body, -W * 0.1, ky, kh/2, kw, kd, kh)
    b.box("roof_dark", -W * 0.1, ky, kh + 0.06, kw - 0.3, kd - 0.3, 0.12)
    b.box(stripe, -W * 0.1, ky - kd/2 - 0.16, kh - 0.55, kw * 0.94, 0.32, 0.95)  # sign band
    sign_bars(b, rng, -W * 0.1, ky - kd/2 - 0.38, kh - 0.55, kw * 0.7, neon)
    b.box("glass_shop", -W * 0.1, ky - kd/2 - 0.05, 1.45, kw * 0.84, 0.1, 2.7)
    n = max(3, int(kw // 1.9))
    for i in range(n + 1):
        x = -W * 0.1 - kw * 0.42 + kw * 0.84 * i / n
        b.box("metal_dark", x, ky - kd/2 - 0.12, 1.45, 0.13, 0.13, 2.8)
    b.box("metal_dark", -W * 0.1 + kw * 0.3, ky - kd/2 - 0.13, 1.3, 1.05, 0.1, 2.6)  # door
    b.box("trim_white", W * 0.34, ky - 1.2, 0.95, 1.7, 1.0, 1.9)       # ice box
    b.box("sign_teal", W * 0.34, ky - 1.74, 1.55, 1.5, 0.08, 0.5)
    facade_windows(b, rng, kw, kd, 1, 2.2, kh - 2.4, p.get("lit", 0.5),
                   sides=("+Y",), win_w=0.95, win_h=1.05)
    roof_clutter(b, rng, kw, kd, kh + 0.1, n=2)
    # canopy on pillars over the pump island
    cw, cd, cz = W * 0.78, 7.5, 4.7
    cy = -D/2 + cd/2 + 2.2
    b.box("canopy", 0, cy, cz, cw, cd, 0.42)
    b.box(stripe, 0, cy - cd/2 - 0.04, cz, cw + 0.15, 0.14, 0.5)       # fascia stripe
    b.box(stripe, -cw/2 - 0.04, cy, cz, 0.14, cd, 0.5)
    b.box(stripe, cw/2 + 0.04, cy, cz, 0.14, cd, 0.5)
    sign_bars(b, rng, 0, cy - cd/2 - 0.14, cz, cw * 0.42, neon)
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.cyl("metal_grey", sx * (cw/2 - 0.8), cy + sy * (cd/2 - 0.8),
                  cz/2 - 0.1, 0.21, cz - 0.2, seg=10)
    for i in range(4):                                                  # light panels
        x = -cw/2 + cw * (i + 0.5) / 4
        b.box("lamp_head", x, cy, cz - 0.26, 1.7, 1.1, 0.09)
    # pump island + pumps + bollards
    b.box("concrete_dark", 0, cy, 0.16, cw * 0.72, 1.7, 0.22)
    for i in range(pumps):
        x = (i - (pumps - 1) / 2) * min(3.4, cw * 0.66 / max(1, pumps - 0.4))
        b.box("pump_body", x, cy, 0.95, 0.78, 0.55, 1.45)
        b.box(stripe, x, cy - 0.3, 1.52, 0.82, 0.08, 0.34)             # pump crown
        b.box("pump_screen", x, cy - 0.31, 1.18, 0.5, 0.06, 0.42)
        b.box("metal_dark", x, cy - 0.31, 0.72, 0.56, 0.06, 0.4)
        b.box("metal_dark", x + 0.46, cy, 0.95, 0.1, 0.34, 1.0, rx=0.22)  # hose
        b.box("hazard_orange", x - 0.75, cy - 0.95, 0.42, 0.2, 0.2, 0.84)  # bollard
        b.box("hazard_orange", x + 0.75, cy - 0.95, 0.42, 0.2, 0.2, 0.84)
    # tall price totem at the street corner
    tx, ty = W/2 - 0.6, -D/2 + 0.8
    b.cyl("metal_dark", tx, ty, 3.9, 0.18, 7.8, seg=8)
    b.box("price_panel", tx, ty, 7.3, 2.5, 0.36, 3.1)
    b.box(stripe, tx, ty - 0.22, 8.45, 2.5, 0.1, 0.62)
    sign_bars(b, rng, tx, ty - 0.3, 8.45, 1.9, neon)
    for r in range(3):                                                  # price rows
        sign_bars(b, rng, tx, ty - 0.24, 7.75 - r * 0.72, 1.75,
                  "neon_amber" if r == 0 else "win_cool")
    # air/water station + crates by the kiosk
    b.box("pump_body", -W/2 + 1.0, ky - 2.6, 0.75, 0.8, 0.6, 1.5)
    b.box("pump_screen", -W/2 + 1.0, ky - 2.94, 1.1, 0.5, 0.06, 0.4)
    for i in range(3):
        b.box("board_wood", W * 0.36 + (i % 2) * 0.95, ky + 1.4, 0.45 + (i // 2) * 0.9,
              0.9, 0.9, 0.9, rz=rng.uniform(-0.2, 0.2))
    if rng.random() < 0.75:                                             # a car at a pump
        _car(b, rng, -cw * 0.22, cy - 2.7, rng.choice(["car_red", "car_blue"]))
    return cz + 0.2

def apply_wrecked(b, rng, intensity, W, D, H):
    """Wrecked decay operator — applicable to ANY building type via the
    recipe param "wrecked": 0..1. Boarded + broken windows, soot/scorch
    gradient, facade cracks, rubble piles, collapsed/tilted sign, leaning
    props, dying lights. Runs after the base operator in build_asset."""
    k = max(0.0, min(1.0, intensity))
    if k <= 0:
        return
    # soot / scorch gradient patches (darker + higher with intensity)
    for face in ("-Y", "+Y", "-X", "+X"):
        span = W if face in ("-Y", "+Y") else D
        fixed = (-D/2 - 0.045 if face == "-Y" else D/2 + 0.045 if face == "+Y"
                 else -W/2 - 0.045 if face == "-X" else W/2 + 0.045)
        n = int(2 + k * 5)
        for _ in range(n):
            t = rng.uniform(-span/2 + 1, span/2 - 1)
            wdt = rng.uniform(1.6, 4.2) * (0.6 + k)
            zc = H * rng.uniform(0.45, 0.92)
            zh = H * rng.uniform(0.3, 0.62) * (0.5 + k * 0.8)
            for band, mat in ((0, "soot_mid"), (1, "soot_dark")):
                zz = zc + band * zh * 0.32
                hh = zh * (1 - band * 0.38)
                if face in ("-Y", "+Y"):
                    b.box(mat, t, fixed, zz, wdt * (1 - band * 0.25), 0.05, hh)
                else:
                    b.box(mat, fixed, t, zz, 0.05, wdt * (1 - band * 0.25), hh)
    # boarded + broken window overlays on the front grid
    cols = max(2, int(W // 2.4))
    rows = max(1, int(H // 2.9))
    for f in range(rows):
        cz = 1.62 + f * 2.9
        if cz > H - 0.5:
            break
        for i in range(cols):
            x = -W/2 + W * (i + 0.5) / cols
            r = rng.random()
            if r < k * 0.55:                                            # boarded
                for j in range(3):
                    b.box("board_wood", x, -D/2 - 0.12, cz - 0.45 + j * 0.45,
                          1.45, 0.07, 0.34, rz=rng.uniform(-0.14, 0.14))
            elif r < k * 0.55 + 0.3:                                    # broken black pane
                b.window("soot_dark", x, -D/2 - 0.06, cz, 1.25, 1.4, "-Y")
                b.box("metal_grey", x, -D/2 - 0.09, cz, 1.25, 0.04, 0.07,
                      rz=rng.uniform(-0.5, 0.5))                        # crack glint bar
    # facade cracks: zigzag thin dark segments running down the front
    for _ in range(int(1 + k * 4)):
        x = rng.uniform(-W/2 + 1, W/2 - 1)
        z = H * rng.uniform(0.7, 0.98)
        while z > 0.6:
            seg = rng.uniform(0.5, 1.0)
            b.box("soot_dark", x, -D/2 - 0.07, z - seg/2, 0.09, 0.05, seg,
                  rz=rng.uniform(-0.35, 0.35))
            x += rng.uniform(-0.3, 0.3)
            z -= seg * 0.92
    # rubble piles at the base (front + one side)
    for _ in range(int(2 + k * 5)):
        side = rng.random()
        if side < 0.72:
            cx, cy = rng.uniform(-W/2, W/2), -D/2 - rng.uniform(0.5, 1.7)
        else:
            cx, cy = W/2 + rng.uniform(0.5, 1.5), rng.uniform(-D/2, D/2)
        for _ in range(int(3 + k * 6)):
            s = rng.uniform(0.28, 0.85) * (0.6 + k * 0.7)
            b.box(rng.choice(["rubble", "concrete_dark", "board_wood"]),
                  cx + rng.uniform(-0.8, 0.8), cy + rng.uniform(-0.6, 0.6),
                  s * 0.32, s, s * rng.uniform(0.6, 1.1), s * 0.65,
                  rx=rng.uniform(-0.5, 0.5), ry=rng.uniform(-0.5, 0.5),
                  rz=rng.uniform(-0.8, 0.8))
    # collapsed / tilted sign on a bent pole at the front corner
    px = W/2 - rng.uniform(0.5, 2.0)
    tilt = rng.uniform(0.18, 0.42) * (0.5 + k)
    b.cyl("metal_dark", px, -D/2 - 1.6, 2.2, 0.13, 4.6, seg=8, ry=tilt * 0.55)
    b.box("price_panel", px + tilt * 2.4, -D/2 - 1.6, 4.35, 3.4, 0.3, 1.5,
          rz=-tilt, ry=tilt * 0.4)
    sign_bars(b, rng, px + tilt * 2.4, -D/2 - 1.82, 4.35, 2.6,
              rng.choice(["win_dim", "neon_amber"]))
    # leaning props: tipped dumpster + fallen board
    b.box("dumpster_green", -W/2 + rng.uniform(1.0, 2.6), -D/2 - 1.5, 0.62,
          2.3, 1.25, 1.3, rx=rng.uniform(0.25, 0.5), rz=rng.uniform(-0.3, 0.3))
    b.box("board_wood", rng.uniform(-W/3, W/3), -D/2 - 0.85, 0.75,
          2.6, 0.08, 1.5, rx=math.radians(-38))
    # dying lights: sparse dim emissive dots along the front
    for _ in range(int(1 + k * 4)):
        x = rng.uniform(-W/2 + 0.6, W/2 - 0.6)
        b.box(rng.choice(["win_dim", "light_amber"]), x, -D/2 - 0.1,
              rng.uniform(2.2, max(2.4, H - 0.6)), 0.32, 0.08, 0.18)

OPERATORS = {
    "apartment": make_apartment, "store": make_store,
    "office_tower": make_office_tower, "warehouse": make_warehouse,
    "diner": make_diner, "streetlamp": make_streetlamp,
    "traffic_light": make_traffic_light, "dumpster": make_dumpster,
    "barricade": make_barricade, "billboard": make_billboard,
    "power_pole": make_power_pole,
    "motel": make_motel, "gas_station": make_gas_station,
}

# ---------------------------------------------------------------- library recipes
# The ENTIRE library is this list: seed + params. Everything else regenerates.
LIBRARY = [
    {"name": "apartment_a", "type": "apartment", "seed": 101, "params": {"w": 15, "d": 10, "floors": 5, "lit": 0.45}},
    {"name": "apartment_b", "type": "apartment", "seed": 202, "params": {"w": 12, "d": 11, "floors": 4, "lit": 0.30}},
    {"name": "store_a", "type": "store", "seed": 303, "params": {"w": 12, "d": 9, "h": 5.2, "lit": 0.4}},
    {"name": "store_b", "type": "store", "seed": 404, "params": {"w": 10, "d": 8, "h": 4.6, "lit": 0.55}},
    {"name": "office_tower_a", "type": "office_tower", "seed": 505, "params": {"w": 16, "d": 14, "floors": 10, "lit": 0.42}},
    {"name": "office_tower_b", "type": "office_tower", "seed": 606, "params": {"w": 13, "d": 13, "floors": 7, "lit": 0.28}},
    {"name": "warehouse_a", "type": "warehouse", "seed": 707, "params": {"w": 21, "d": 14, "h": 7.5, "lit": 0.35}},
    {"name": "warehouse_b", "type": "warehouse", "seed": 808, "params": {"w": 17, "d": 12, "h": 6.5, "lit": 0.2}},
    {"name": "diner_a", "type": "diner", "seed": 909, "params": {"w": 13, "d": 9, "h": 4.4, "lit": 0.6}},
    {"name": "diner_b", "type": "diner", "seed": 111, "params": {"w": 11, "d": 8, "h": 4.0, "lit": 0.5}},
    {"name": "streetlamp", "type": "streetlamp", "seed": 1, "params": {"h": 6.0}},
    {"name": "traffic_light", "type": "traffic_light", "seed": 2, "params": {}},
    {"name": "dumpster", "type": "dumpster", "seed": 3, "params": {}},
    {"name": "barricade", "type": "barricade", "seed": 4, "params": {}},
    {"name": "billboard_a", "type": "billboard", "seed": 5, "params": {"w": 9.0}},
    {"name": "power_pole", "type": "power_pole", "seed": 6, "params": {}},
    # v2: motel + gas station types; "wrecked" is a decay operator param
    # that applies on top of ANY building type (0..1 intensity).
    {"name": "motel_a", "type": "motel", "seed": 1212, "params": {"w": 22, "d": 9, "rooms": 8, "lit": 0.45}},
    {"name": "motel_b", "type": "motel", "seed": 1313, "params": {"w": 18, "d": 9, "rooms": 6, "lit": 0.3, "wrecked": 0.65}},
    {"name": "gas_station_a", "type": "gas_station", "seed": 1414, "params": {"w": 20, "d": 16, "pumps": 4, "lit": 0.6}},
    {"name": "gas_station_b", "type": "gas_station", "seed": 1515, "params": {"w": 16, "d": 14, "pumps": 2, "lit": 0.4, "wrecked": 0.8}},
    {"name": "apartment_wrecked", "type": "apartment", "seed": 1616, "params": {"w": 14, "d": 10, "floors": 4, "lit": 0.15, "wrecked": 0.9}},
    {"name": "diner_wrecked", "type": "diner", "seed": 1717, "params": {"w": 12, "d": 9, "h": 4.2, "lit": 0.2, "wrecked": 0.7}},
    {"name": "store_wrecked", "type": "store", "seed": 1818, "params": {"w": 11, "d": 8, "h": 4.8, "lit": 0.2, "wrecked": 0.75}},
    {"name": "warehouse_wrecked", "type": "warehouse", "seed": 1919, "params": {"w": 18, "d": 12, "h": 6.8, "lit": 0.12, "wrecked": 0.85}},
]

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for block in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights):
        for item in list(block):
            if item.users == 0:
                block.remove(item)

def build_asset(recipe, origin=(0, 0, 0), yaw=0.0, name=None):
    rng = random.Random(recipe["seed"])
    b = Builder(name or recipe["name"], origin=origin, yaw=yaw)
    p = dict(recipe["params"])
    height = OPERATORS[recipe["type"]](b, rng, p)
    wrecked = p.get("wrecked", 0)
    if wrecked:
        apply_wrecked(b, rng, wrecked, p.get("w", 12), p.get("d", 10),
                      height or p.get("h", 5.0))
    return b

def export_library():
    stats = []
    for recipe in LIBRARY:
        clear_scene()
        b = build_asset(recipe)
        objs = b.build()
        bpy.ops.object.select_all(action='DESELECT')
        for o in objs:
            o.select_set(True)
        glb = os.path.join(ASSETS, recipe["name"] + ".glb")
        bpy.ops.export_scene.gltf(filepath=glb, export_format='GLB',
                                  use_selection=True, export_apply=True)
        recipe_path = os.path.join(RECIPES, recipe["name"] + ".json")
        with open(recipe_path, "w") as f:
            json.dump(recipe, f, indent=1, sort_keys=True)
        entry = {"name": recipe["name"], "type": recipe["type"],
                 "seed": recipe["seed"], "tris": b.tri_count(),
                 "objects": len(objs), "glb_bytes": os.path.getsize(glb),
                 "recipe_bytes": os.path.getsize(recipe_path),
                 "geometry_hash": b.geometry_hash()}
        stats.append(entry)
        print("ASSET", json.dumps(entry))
    with open(os.path.join(ROOT, "library_recipes.json"), "w") as f:
        json.dump(LIBRARY, f, indent=1)
    with open(os.path.join(ROOT, "library_stats.json"), "w") as f:
        json.dump(stats, f, indent=1)
    print("LIBRARY_TOTAL recipe_bytes=%d glb_bytes=%d tris=%d" % (
        sum(s["recipe_bytes"] for s in stats),
        sum(s["glb_bytes"] for s in stats),
        sum(s["tris"] for s in stats)))
    return stats

# ---------------------------------------------------------------- city block
def build_block():
    clear_scene()
    rng = random.Random(20261218)
    ground = Builder("block_ground")
    # asphalt base + two crossing streets are implied by sidewalk quadrants
    ground.box("asphalt", 0, 0, -0.06, 110, 88, 0.12)
    # sidewalk quadrant slabs (streets: |x|<6 vertical, |y|<6 horizontal)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ground.box("sidewalk", sx * 30, sy * 24, 0.09, 48, 36, 0.18)
    # center dashes
    for t in range(-50, 51, 6):
        if abs(t) > 8:
            ground.box("paint_yellow", 0, t, 0.015, 0.28, 2.6, 0.03)
            ground.box("paint_yellow", t, 0, 0.015, 2.6, 0.28, 0.03)
    # crosswalks at the intersection
    for i in range(-2, 3):
        ground.box("paint_white", i * 1.9, -8.6, 0.015, 1.1, 3.4, 0.03)
        ground.box("paint_white", i * 1.9,  8.6, 0.015, 1.1, 3.4, 0.03)
        ground.box("paint_white", -8.6, i * 1.9, 0.015, 3.4, 1.1, 0.03)
        ground.box("paint_white",  8.6, i * 1.9, 0.015, 3.4, 1.1, 0.03)
    ground.build()
    total_tris = ground.tri_count()
    total_objs = len(ground.data)

    # (type, seed, params, x, y, yaw_deg) — fresh seeds, same operators
    placements = [
        ("office_tower", 5001, {"w":16,"d":14,"floors":11,"lit":0.45}, -20, 20, 0),
        ("apartment",    5002, {"w":15,"d":10,"floors":5,"lit":0.5},   -38, 17, 0),
        ("store",        5003, {"w":12,"d":9,"h":5.2,"lit":0.4},      -14, 12.5, 0),
        ("diner",        5004, {"w":13,"d":9,"h":4.4,"lit":0.6},       16, 13, 180),
        ("apartment",    5005, {"w":13,"d":11,"floors":6,"lit":0.38},  32, 18, 180),
        ("office_tower", 5006, {"w":13,"d":13,"floors":8,"lit":0.3},   44, 20, 180),
        ("store",        5007, {"w":11,"d":8,"h":4.8,"lit":0.55},      13, -12.5, 180),
        ("warehouse",    5008, {"w":21,"d":14,"h":7.5,"lit":0.35},     32, -18, 180),
        ("apartment",    5009, {"w":14,"d":10,"floors":4,"lit":0.42}, -17, -16, 0),
        ("store",        5010, {"w":10,"d":8,"h":4.6,"lit":0.5},      -31, -12.5, 0),
        ("warehouse",    5011, {"w":17,"d":12,"h":6.5,"lit":0.25},    -43, -19, 0),
        ("billboard",    5012, {"w":10},  -11, 30, 15),
        ("billboard",    5013, {"w":9},    26, -30, 195),
        ("office_tower", 5014, {"w":15,"d":14,"floors":13,"lit":0.4},   2, 38, 0),
        ("apartment",    5015, {"w":15,"d":10,"floors":7,"lit":0.45}, -24, 36, 0),
        ("office_tower", 5016, {"w":14,"d":13,"floors":9,"lit":0.35},  30, 37, 0),
        ("store",        5017, {"w":12,"d":9,"h":5.2,"lit":0.5},      -2, 24, 0),
    ]
    # NOTE yaw: front faces -Y at yaw 0; buildings north of E-W street face
    # south toward camera street with yaw 0 if placed +y... corrected below
    # by explicit facing: north side (+y) yaw 0 (front -Y = toward street),
    # south side (-y) yaw 180 (front +Y = toward street).
    fixed = []
    for typ, seed, params, x, y, yaw in placements:
        if typ != "billboard":
            yaw = 0 if y > 0 else 180
        fixed.append((typ, seed, params, x, y, yaw))
    for typ, seed, params, x, y, yaw in fixed:
        recipe = {"name": f"block_{typ}_{seed}", "type": typ, "seed": seed, "params": params}
        b = build_asset(recipe, origin=(x, y, 0.18), yaw=math.radians(yaw),
                        name=recipe["name"])
        objs = b.build()
        total_tris += b.tri_count(); total_objs += len(objs)

    # street props along both streets
    prop_spots = []
    for t in (-36, -20, 20, 36):
        prop_spots += [("streetlamp", t, 6.8, 0), ("streetlamp", t, -6.8, 180),
                       ("streetlamp", 6.8, t, 90), ("streetlamp", -6.8, t, 270)]
    for x, y, yaw in ((7.2, 7.2, 225), (-7.2, -7.2, 45), (7.2, -7.2, 135), (-7.2, 7.2, 315)):
        prop_spots.append(("traffic_light", x, y, yaw))
    prop_spots += [("dumpster", -25, -8.6, 8), ("dumpster", 22, 8.8, 190),
                   ("dumpster", -9.0, 26, 90),
                   ("barricade", 3.2, -14, 12), ("barricade", -3.4, -17.5, -8),
                   ("barricade", 14, 3.0, 100),
                   ("power_pole", -8.4, -26, 0), ("power_pole", -8.4, -44, 0),
                   ("power_pole", 30, 8.4, 90), ("power_pole", 46, 8.4, 90)]
    for i, (typ, x, y, yaw) in enumerate(prop_spots):
        recipe = {"name": f"prop_{typ}_{i}", "type": typ, "seed": 7000 + i,
                  "params": {"h": 6.0} if typ == "streetlamp" else {}}
        b = build_asset(recipe, origin=(x, y, 0.18 if abs(x) > 6.5 or abs(y) > 6.5 else 0.0),
                        yaw=math.radians(yaw), name=recipe["name"])
        objs = b.build()
        total_tris += b.tri_count(); total_objs += len(objs)

    # ---- night lighting: moon + amber lamp pools (few real lights) ----
    world = bpy.data.worlds["World"] if "World" in bpy.data.worlds else bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.012, 0.02, 0.045, 1.0)
    bg.inputs[1].default_value = 0.32
    def add_light(name, typ, loc, energy, color, rot=(0, 0, 0)):
        ld = bpy.data.lights.new(name, typ)
        ld.energy = energy; ld.color = color
        ob = bpy.data.objects.new(name, ld)
        ob.location = loc; ob.rotation_euler = rot
        bpy.context.scene.collection.objects.link(ob)
        return ob
    add_light("Moon", 'SUN', (0, 0, 60), 0.55, (0.55, 0.68, 1.0),
              rot=(math.radians(52), 0, math.radians(-35)))
    for i, (x, y) in enumerate(((0, 0), (-20, 7), (20, -7), (7, 20), (-7, -20), (32, 7))):
        add_light(f"LampPool_{i}", 'POINT', (x, y, 5.6), 900, (1.0, 0.62, 0.28))
    add_light("DinerGlow", 'POINT', (16, 7, 4), 500, (1.0, 0.3, 0.6))
    add_light("StoreGlow", 'POINT', (-14, 6, 4), 400, (0.2, 0.8, 1.0))

    # ---- camera: street-level corner view down the intersection ----
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 26
    cam = bpy.data.objects.new("Camera", cam_data)
    cam.location = (-3.5, -40, 6.5)
    target = Vector((5, 16, 9))
    cam.rotation_euler = (target - Vector(cam.location)).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam

    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 32
    scene.cycles.use_denoising = True
    scene.cycles.device = 'CPU'
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.view_settings.view_transform = 'AgX'
    try:
        scene.view_settings.look = 'Medium High Contrast'
    except Exception:
        pass
    scene.view_settings.exposure = 0.1
    scene.render.image_settings.file_format = 'JPEG'
    scene.render.image_settings.quality = 90
    blend_path = os.path.join(OUTPUT, "kkrieger-city-block.blend")
    jpg_path = os.path.join(OUTPUT, "kkrieger-city-block.jpg")
    scene.render.filepath = jpg_path
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)   # save BEFORE render
    print(f"BLOCK tris={total_tris} objects={total_objs} blend={blend_path}")
    bpy.ops.render.render(write_still=True)
    print(f"BLOCK_RENDERED jpg={jpg_path} bytes={os.path.getsize(jpg_path)}")
    with open(os.path.join(ROOT, "block_stats.json"), "w") as f:
        json.dump({"tris": total_tris, "objects": total_objs,
                   "blend_bytes": os.path.getsize(blend_path),
                   "jpg_bytes": os.path.getsize(jpg_path)}, f, indent=1)

def determinism_check():
    recipe = [r for r in LIBRARY if r["name"] == "apartment_a"][0]
    b = build_asset(recipe)
    print("DETERMINISM apartment_a hash=%s tris=%d" % (b.geometry_hash(), b.tri_count()))

if __name__ == "__main__":
    mode = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "all"
    if mode in ("all", "library"):
        export_library()
    if mode in ("all", "block"):
        build_block()
    if mode == "determinism":
        determinism_check()
    print("DONE", mode)
