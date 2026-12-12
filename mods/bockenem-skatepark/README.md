# Skatepark Bockenem (Germany) — BMX Streets Custom Map

**Real-world location:** Karl-Binder-Straße, 31167 Bockenem, Lower Saxony, Germany (near Karl-Binder-Stadion / Freibad).  
**Surface:** Outdoor municipal asphalt pad with modular skate/BMX obstacles.

> **Status:** Parametric baseline layout generated from `layout.json`. Because detailed public blueprints of Bockenem's exact obstacle placement are not published online, drop aerial screenshots and ground photos into [`references/`](references/) so every ramp height, radius, rail angle, and surrounding landmark can be matched 1:1.

---

## Files

- [`layout.json`](layout.json) — Human-readable obstacle list in meters (1 unit = 1m). Edit dimensions/positions here and re-run `generate_park.py`.
- [`generate_park.py`](generate_park.py) — Builds:
  - `output/bockenem_skatepark.obj` & `output/bockenem_skatepark.glb` (grouped by obstacle name)
  - `output/grind_splines.json` (world coordinates for every rail, coping, and ledge edge)
  - `output/bockenem_blueprint.png` (top-down dimensioned layout preview)
  - `output/asphalt_albedo.png`, `output/asphalt_normal.png`, `output/asphalt_hdrp_maskmap.png`

---

## Unity `2022.3.5f1` (HDRP) Export Workflow (on Gaming PC)

1. Open your BMX Streets Map Template project in **Unity 2022.3.5f1** (HDRP) with the community **BMX Streets Map Exporter** package installed.
2. Import `output/bockenem_skatepark.obj` (Scale Factor `1.0`, `Generate Colliders` enabled on rideable meshes, or separate smooth MeshColliders on ramps/transitions).
3. Create HDRP/Lit materials using `output/asphalt_albedo.png`, `output/asphalt_normal.png` (mark as Normal Map), and `output/asphalt_hdrp_maskmap.png` (sRGB **unchecked**).
4. Assign BMX Streets surface tags/layers:
   - Rideable concrete/asphalt/ramps → Rideable surface layer
   - Grindable edges (`grind_splines.json`) → Place community Grind Splines along each listed `p0 -> p1` segment (copings, flatbar, hubba ledge, funbox rail).
   - Add player spawn point at `spawn_point` from `layout.json`.
5. Export the map bundle using the Map Exporter and copy it to:
   `Documents\BMX Streets\Maps\BockenemSkatepark\`
