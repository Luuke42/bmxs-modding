# Skatepark Bockenem (Germany) — BMX Streets Custom Map

**Real-world location:** Kinder- und Jugendtreff „Konfetti“, Karl-Binder-Straße 6, 31167 Bockenem, Lower Saxony, Germany.  
**Obstacles:** Precast concrete **Populär** skatepark elements on an angled trapezoidal municipal asphalt pad.

---

## Recreated Obstacles (Matched From Aerial + 6 Ground Photos)

1. **Angled Trapezoidal Asphalt Pad** (`~30m × 20m` matching `references/aerial_google_maps.jpg`).
2. **North Populär Concrete Bank Ramp** (`references/ref06_populaer_bank_ramp.jpg`, `ref04`):
   - `3.60m` wide × `1.50m` tall precast concrete bank with curved bottom lip, steel transition plate, rounded rollover deck, and 3-sided galvanized vertical-picket safety guardrail.
3. **South Populär Concrete Quarter Pipe** (`references/ref04`, `ref05`):
   - `2.75m` wide × `1.50m` tall steep concrete transition with steel coping, bottom transition plate, and 3-sided galvanized vertical-picket safety guardrail.
4. **Central Populär Funbox / Pyramid with Hubba & 3-Stair** (`references/ref02`, `ref04`, `ref05`):
   - North & South concrete banks (`0.75m` center deck) + West 3-sided **hipped pyramid bank** with mitered metal transition plates.
   - East **up-flat-down concrete Hubba ledge** with galvanized steel angle-iron coping.
   - East **3-stair concrete set** tucked beside the hubba + iconic green wheelie bin.
5. **West Precast Concrete Curb / Manual Pad** (`references/ref01_curb_west_trees.jpg`, `ref03`):
   - `3.80m × 0.90m × 0.32m` 2-segment concrete ledge with steel coping edges.
6. **West Galvanized Square Flatbar Rail** (`references/ref02`, `ref03_flatbar_curb_pavilion.jpg`):
   - `4.40m` long × `0.36m` high square steel rail on 4 square legs along the west edge.
7. **Surrounding Bockenem Scenery** (`scenery_*` mesh groups for easy Unity layer separation):
   - **Jugendtreff „Konfetti“** two-story brown building with red-tile pitched roof along the East side, perimeter fence & hedge, West spruce & Lombardy poplar tree lines, and North wooden park shelter.

---

## Generated Outputs

Run `python generate_park.py` to rebuild everything in `output/`:
- `bockenem_skatepark.obj` & `bockenem_skatepark.glb` — Full grouped 3D park (obstacles + surroundings, `1 unit = 1 meter`, Y-up).
- `bockenem_obstacles_only.obj` & `bockenem_obstacles_only.glb` — Rideable pad + obstacles only (ideal for clean Unity MeshColliders).
- `grind_splines.json` — World-space start/end coordinates for every rail, coping, curb edge, and the 3-segment up-flat-down hubba ledge.
- `asphalt_*` & `concrete_*` — 1024px tileable PBR textures (`albedo`, `normal`, `hdrp_maskmap`) for weathered asphalt and precast Populär concrete.
- `bockenem_blueprint.png`, `preview_looking_north.png`, `preview_isometric.png` — Visual verification renders.

---

## Unity `2022.3.5f1` (HDRP) Export Workflow (on Gaming PC)

1. Import `output/bockenem_skatepark.obj` (and/or `bockenem_obstacles_only.obj` for clean colliders) into your Unity `2022.3.5f1` HDRP BMX Streets Map Template project (`Scale Factor = 1.0`).
2. Assign HDRP/Lit materials:
   - `asphalt_pad` → `asphalt_albedo.png`, `asphalt_normal.png`, `asphalt_hdrp_maskmap.png` (sRGB unchecked).
   - `north_populaer_bank`, `south_populaer_quarter`, `center_populaer_funbox*`, `west_concrete_curb` → `concrete_albedo.png`, `concrete_normal.png`, `concrete_hdrp_maskmap.png`.
   - `*_metal_*`, `*_railing*`, `west_square_flatbar*` → Galvanized steel HDRP/Lit (Metallic `0.82`, Smoothness `0.55`).
3. Create BMX Streets **Grind Splines** along every segment in `output/grind_splines.json`.
4. Place the rider spawn at `spawn_point` in `layout.json` and export to `Documents\BMX Streets\Maps\BockenemSkatepark\`.
