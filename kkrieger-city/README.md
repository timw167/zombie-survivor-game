# Kkrieger City — our own procedural city assets

MR.J's direction: stop depending on other people's models. Make our own
apartments, stores, buildings and props the .kkrieger way — operator
recipes, not stored geometry or textures.

**The whole 24-asset library is a 3,161-byte recipe file**
(`library_recipes.json`). Each asset is a seed + a few parameters
(71–155 bytes). `generate_city.py` deterministically regenerates the
geometry and procedural materials. No image textures, no downloads,
no attribution, unlimited variants: change the seed, get a new building.

## Operator stack

Every building is built by the same stack of operators, in order:

1. **Footprint** — width/depth from the recipe
2. **Massing** — main volume, plinth, cornice/parapet, roof slab
3. **Floors** — floor count / height from the recipe
4. **Facade grid** — window columns derived from footprint width
5. **Windows** — emissive planes (warm / cool / dim / dark glass),
   lit ratio from the recipe, seeded per window
6. **Storefront / signage** — glass shopfront, mullions, striped awning,
   sign band with emissive lettering bars (no text geometry, no textures)
7. **Roof clutter** — AC boxes, vents, water tank, antenna + beacon
8. **Props** — streetlamp, traffic light, dumpster, barricade,
   billboard, power pole as their own small operators

Geometry is accumulated per material and emitted as one joined mesh per
material per asset, so a whole apartment block is ~13 objects and
~1,250 tris. Materials are flat procedural Principled + emission —
that's what makes the GLBs tiny and the night look work: lit windows
and neon signs glow without a single texture.

Asset types: apartment (balconies, AC units, entrance canopy),
store/shopfront (awning, sign band, display glass), office tower
(curtain-wall grid, crown, antenna), warehouse (sawtooth roof with
skylights, segmented loading door, dock), diner (rounded corner,
neon bands, roof sign), motel (two-storey balcony walkway + railing,
numbered doors, lit/curtained/broken room windows, tall neon VACANCY
pole sign, parking strip with cars), gas station (canopy on pillars
with under-canopy light panels, pump row, kiosk/storefront, tall price
totem, painted forecourt), plus the six street props. Two seeded
variants of each building are exported; the block proof uses fresh
seeds again.

**Wrecked operator (v2):** any building recipe can carry
`"wrecked": 0..1`. After the base operator runs, `apply_wrecked`
layers on boarded + broken windows, soot/scorch gradient patches,
facade cracks, rubble piles, a collapsed/tilted sign on a bent pole,
leaning props and dying lights — seeded intensity, same tiny recipe.
Exported proof variants: motel_b (0.65), gas_station_b (0.8),
apartment_wrecked (0.9), diner_wrecked (0.7), store_wrecked (0.75),
warehouse_wrecked (0.85).

## How the research informed it

- **SynthCity** (Jeff Beene, three.js — discourse.threejs.org/t/59887):
  infinite procedural cyberpunk city; OBJ models with hand-made
  materials; neon from additive blending + bloom. Takeaways applied:
  emissive-first night look, simple geometry + strong materials beats
  detailed geometry, and (next step) chunked/instanced streaming for
  an endless city. License of its source was not verified from the
  thread, so **no code or assets were reused — techniques only**,
  all code here is original.
- **MR.J's open-source city survey**: five paradigms. We picked
  **rule-based generation** (ProbableTrain/watabou lineage) because
  Dead Zone is fictional — OSM/GIS tools (Arnis, OSM2World, Blosm)
  rebuild real places we don't need, and neural generators
  (CityDreamer/GaussianCity) need 24 GB+ VRAM under a custom
  NTU S-Lab license. License traps noted and avoided: Buildify
  (no selling derivatives), Unreal City Sample (source-available,
  not OSS). **Constraint solvers** (WaveFunctionCollapse /
  MarkovJunior, MIT) are the documented next step for facade/module
  adjacency rules — deliberately not v1 scope creep. Infinigen
  (BSD-3, Blender) is the reference if photoreal procedural detail
  is ever wanted.

## License stance

100% ours. Original code, original operators, procedural materials.
Nothing from Sketchfab, BlendSwap, SynthCity, or any survey project
is included. The kkriegered Tier A assets were style reference only
(night mood, emissive signage) and are not used in this library.

## Regenerate

Cloud Blender 5.3.1 headless (Eevee unavailable headless here;
Cycles CPU, low samples):

```bash
BL=~/workspace/blender-cloud/blender-5.3.1-linux-x64/blender
$BL --background --factory-startup --python generate_city.py -- library  # GLBs + recipes
$BL --background --factory-startup --python generate_city.py -- block    # block .blend + JPG
$BL --background --factory-startup --python generate_city.py -- all
$BL --background --factory-startup --python generate_city.py -- determinism
```

New variant = add one line to `LIBRARY` in `generate_city.py`
(name, type, seed, params) and re-run `library`. ~120 bytes.

## Layout

- `generate_city.py` — operators + library + block composer
- `library_recipes.json` — the entire library (1,914 bytes)
- `recipes/*.json` — per-asset recipes
- `assets/*.glb` — exported GLBs (optional; recipes regenerate them)
- `output/kkrieger-city-block.blend` / `.jpg` — composed block proof
- `MANIFEST.md` — sizes, tris, comparison, verification

## Next steps

1. **WFC-style facade/module rules** — adjacency constraints so
   storefronts, balconies, signs and roof clutter compose with
   variety instead of pure seeded chance (MarkovJunior/WFC lineage).
2. **Chunk streaming like SynthCity** — generate city chunks around
   the player from seeds, instance repeated props/windows; the
   recipe-per-building model makes an endless Dead Zone city cheap.
3. **Game integration** — export a block/chunk as one GLB (or
   instanced GLBs) for the web game; emissive windows/signs map
   directly to the game's night look, bloom optional.
4. **More operators** — motel, gas station, church, parking garage,
   elevated rail, wrecked variants (boarded windows, broken signs)
   for Dead Zone decay; procedural grime via vertex-color noise.
5. **Interior suggestion** — lit-window depth boxes / silhouettes
   behind glass for hero buildings only.

## Honest limits (v1)

Stylized low-poly, not realistic: flat materials, no grime/decay yet,
signage is lettering bars not readable text, windows are emissive
planes (no interiors), streets are a simple grid intersection.
That's the trade for 120-byte buildings — detail operators can be
layered on without changing the recipe model.
