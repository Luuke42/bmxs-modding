# Troyes Bowl Skatepark (2014) — BMX Streets Map Mod

Parametric 3D recreation of the **Bowl de Troyes** (Rue Fernand Giroux / Rue Coulommière, Parc des Deux Rives, 10000 Troyes, France) as it stood in **2014** (original 2006 poured concrete bowl, prior to the August 2025 concrete resurfacing).

## Verified Site Data vs. Estimated Details (First Draft)

### Verified from Open Data & Public Documentation
- **Exact site footprint & orientation:** OpenStreetMap `WAY 131879420` (`Bowl de Troyes`, `48.29994° N, 4.06310° E`) measures **25.4 m × 38.7 m** (~960 m²), matching the City of Troyes published figure (~900 m², 25 m × 35 m). Model pad is **25.0 m × 38.0 m** (`X ∈ [-12.5, +12.5]`, `Z ∈ [-19.0, +19.0]`, `+Z` = NNE along the bowl's long axis).
- **Surrounding real-world layout (OSM):**
  - Small utility pavilion/shelter immediately north of the bowl (`x=[1.3, 8.4], z=[24.8, 29.6]`).
  - **Rue Fernand Giroux** + parallel red-asphalt cycleway along the west side, bordering **Le Parc des Deux Rives**.
  - East footpath, **Rue Coulommière**, **Rue de la Bertauche**, and urban residential/office blocks to the east.
  - `lit=no` on the bowl itself (no overhead floodlights).
- **Core 2014 bowl architecture (`skateparks.fr`, `ridemypark.com`, `troyeslachampagne.com`, `sk8.net`, `jackspots.fr`):**
  - Two large concrete half-bowls separated by a **central dual-height spine** (*"deux demi-bowls séparés par un spine doté de deux hauteurs différentes"*).
  - Multiple spines, sweeping angled/rounded bowl corners, quarter-pipe transitions, tall vertical wall extension (*"walls"*), and adjacent street curb/rail elements.
  - Weathered 2006→2014 raw concrete aesthetic (original graffiti artwork by third-party artists is intentionally not reproduced).

### Estimated Dimensions (Easy to Refine in `layout.json`)
Exact engineering blueprints with transition radii and depths are not publicly archived, so the following dimensions were engineered for realistic French BMX bowl proportions and seamless BMX Streets flow:
- **North Deep Half-Bowl:** `2.20 m` depth (`L = 2.30 m` smooth circular transition, `r_inner = 3.0 m` rounded corners).
- **North Vert Wall Extension:** `3.00 m` total height (`0.80 m` near-vertical extension above the `2.20 m` north center lip, `5.6 m` wide, with top deck and safety railings).
- **Central Dual-Height Spine:** Low west half (`1.55 m` high, `4.2 m` wide) with a **180° radial half-volcano nose** leaving a `2.15 m` west carving channel, stepping smoothly (`1.2 m` sloped ramp) up to the high east half (`2.20 m` high, `7.6 m` wide) mitered seamlessly into the east bowl wall.
- **South Shallow Half-Bowl:** `1.60 m` depth (`L = 1.70 m`), **west roll-in** (`2.5 m` wide), and a **secondary N–S spine** (`1.60 m` high with a 180° north nose) dividing the shallow bowl from the SE pocket.
- **South Street Apron:** `4.8 m` concrete plaza along the south deck (`y = 1.60 m`) with a steel-edged concrete ledge (`5.6 m × 0.9 m × 0.44 m`), low round flatrail (`4.8 m × 0.38 m`), and corner launch bank (`0.85 m`).

If you have photos, video stills, or corrections for any specific 2014 hip, spine height, or street module, drop them locally into `references/` (gitignored) and update `layout.json` — never edit meshes by hand in Unity.

## Geometry & Verification
- Generated purely from `layout.json` by `generate_park.py` using closed convex solids (`1810` solid groups, **100% positive signed volume**, `normal_agree == 1.00`) and X-mirrored export for Unity import.
- **60 grind splines** (`output/grind_splines.json`) along all straight/curved bowl copings, dual-height central spine, secondary spine, vert extension lip, street curb edges, bank lip, and flatrail — verified within **≤ 3.69 cm** of actual mesh geometry.

## Regenerating Assets (Python 3.8+ with `numpy`, `Pillow`)
```powershell
cd mods/troyes-bowl-2014
python generate_park.py
```

## Building for BMX Streets (Unity 2022.3.5f1 HDRP)
1. Copy into your Unity `2022.3.5f1` HDRP project:
   - `mods/troyes-bowl-2014/unity-package/Editor/` → `Assets/TroyesBowl2014/Editor/`
   - `mods/troyes-bowl-2014/output/` → `Assets/TroyesBowl2014/output/`
   - Shared textures from `mods/bockenem-skatepark/output/textures/` (`asphalt`, `galvanized_steel`, `grass`, `foliage`, `bark`, `bockenem_skybox.png`) → `Assets/TroyesBowl2014/output/textures/` *(if Bockenem is already in the same Unity project, the builder falls back automatically to `Assets/BockenemSkatepark/output/textures/`)*.
2. In Unity, run **Tools → BMX Streets → Troyes Bowl 2014 → Build All (Setup + Bake + Export)**, or via CLI (with Editor closed):
   ```powershell
   "<Unity 2022.3.5f1>\Editor\Unity.exe" -batchmode -projectPath "<HDRP-Project>" -executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll -logFile troyes_build.log -quit
   ```
3. Copy `Exports/TroyesBowl2014/Troyes Bowl 2014` (no extension) and `Exports/TroyesBowl2014/Troyes Bowl 2014.png` into `%USERPROFILE%\Documents\BMX Streets\Maps\`.

*Note: `TroyesBowl2014Builder.cs` has not yet been compiled in Unity on the gaming PC.*
