# Kkrieger City — Manifest (v2: motel, gas station, wrecked operator)

All assets are 100% ours: original procedural operators, no downloaded
models, no image textures (0 images in every GLB, verified by re-parse).

## Library

| Asset | Type | Seed | Recipe bytes | GLB bytes | Tris | Objects |
|---|---|---:|---:|---:|---:|---:|
| apartment_a | apartment | 101 | 130 | 78,368 | 1,252 | 13 |
| apartment_b | apartment | 202 | 129 | 56,664 | 850 | 13 |
| store_a | store | 303 | 117 | 33,244 | 446 | 11 |
| store_b | store | 404 | 118 | 32,816 | 420 | 12 |
| office_tower_a | office_tower | 505 | 137 | 54,952 | 824 | 12 |
| office_tower_b | office_tower | 606 | 136 | 41,576 | 576 | 12 |
| warehouse_a | warehouse | 707 | 127 | 36,572 | 522 | 10 |
| warehouse_b | warehouse | 808 | 126 | 33,932 | 460 | 11 |
| diner_a | diner | 909 | 117 | 28,536 | 412 | 8 |
| diner_b | diner | 111 | 117 | 28,484 | 412 | 8 |
| streetlamp | streetlamp | 1 | 88 | 8,252 | 108 | 3 |
| traffic_light | traffic_light | 2 | 81 | 10,304 | 148 | 4 |
| dumpster | dumpster | 3 | 71 | 9,212 | 148 | 2 |
| barricade | barricade | 4 | 73 | 12,788 | 156 | 5 |
| billboard_a | billboard | 5 | 88 | 15,152 | 200 | 5 |
| power_pole | power_pole | 6 | 75 | 11,028 | 168 | 3 |
| motel_a | motel | 1212 | 121 | 172,452 | 2,956 | 23 |
| motel_b | motel | 1313 | 139 | 222,628 | 3,748 | 29 |
| gas_station_a | gas_station | 1414 | 133 | 96,720 | 1,446 | 27 |
| gas_station_b | gas_station | 1515 | 151 | 175,356 | 2,888 | 30 |
| apartment_wrecked | apartment | 1616 | 155 | 209,992 | 3,550 | 21 |
| diner_wrecked | diner | 1717 | 142 | 107,148 | 1,720 | 17 |
| store_wrecked | store | 1818 | 143 | 118,332 | 1,854 | 21 |
| warehouse_wrecked | warehouse | 1919 | 153 | 161,524 | 2,690 | 19 |
| **Total (24 assets)** | | | **2,867** | **1,756,032** | **27,954** | **319** |

- Whole library as one recipe file (`library_recipes.json`): **3,161 bytes**.
- Per-asset recipes: 71–155 bytes each (target was <2 KB/asset).
- Exported GLBs total 1,756,032 bytes (~1.67 MiB) — and they are optional;
  the recipes regenerate them deterministically.

## City block proof

- `output/kkrieger-city-block.blend` — 288,878 bytes, saved before render,
  reopened headless verified: 299 objects (289 meshes + lights/camera).
- `output/kkrieger-city-block.jpg` — 1280x720 JPEG, 138,027 bytes,
  Cycles CPU 32 samples + denoising, PIL-verified.
- Block geometry: **15,858 tris** total (target <300k), built only
  from our operators with fresh seeds (5001–5017 buildings/billboards,
  7000+ props) — proof the recipes, not the GLBs, are the library.
- Every building <1,300 tris (target <20k).

## The kkrieger comparison

| Source | Size | What you get |
|---|---:|---|
| Sketchfab Cyberpunk batch 1 raw (20 models) | 277 MiB | Other people's models, mixed licenses, logo/NoAI flags |
| Sketchfab Tier A kkriegered (7 models) | 9.10 MiB | Same, shrunk; still not ours |
| **Our library recipes (16 assets)** | **3,161 bytes** | **Ours, unlimited seeded variants** |
| Our exported GLBs (16 assets) | 0.47 MiB | Game-ready, zero textures, zero attribution |
| Our whole city block .blend | 0.28 MiB | 15,858 tris, streets/props/lighting included |

Recipes are ~150,000x smaller than the raw Sketchfab batch and ~5,000x
smaller than the kkriegered Tier A set — and every new seed is a new
building for ~120 bytes.

## Verification

- GLBs re-parsed independently (header, JSON chunk, index counts):
  tri counts match generator exactly for all 16; 0 embedded images.
- Determinism: `apartment_a` regenerated in two separate Blender runs —
  identical geometry SHA-256
  `41a44822d2cd52d9d16f80db93b991c788729174281502c2d1c71048b09f55a2`,
  1,252 tris both times.
- JPG PIL-decodes: JPEG 1280x720 RGB.
- .blend reopens headless with camera + all meshes present.
- Render visually checked: night intersection, lit windows, storefront
  awning/sign, billboards, traffic light, barricades, power pole,
  apartment balconies (right), office towers (backdrop).
