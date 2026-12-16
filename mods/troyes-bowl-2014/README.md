# Troyes Bowl (2014) + Skatepark de La Chapelle-Saint-Luc — BMX Streets Map Mod

Dual-park BMX Streets custom map recreating both iconic Troyes-area concrete parks side by side with two flush roll-over concrete connecting walkways so riders can link both spots in one continuous line.

Built 1:1 from the owner's 6 ground reference photos + 2 top-down satellite views (all kept strictly local / never committed) and OpenStreetMap footprints (`WAY 131879420` & `WAY 434862561`).

## Included Parks & Features

### 1. Bowl de Troyes (2014) — `X ∈ [-12.5, +12.5], Z ∈ [-19.0, +19.0]` (25 × 38 m)
- **Twin U-shaped sunken half-bowls (`y = 0.00 m → 1.65 m`):** `ROULA 3` (`+X`) and `MGEL` (`-X`) bowls meeting seamlessly back-to-back along the full-length **dual-height central spine** (`1.35 m → 1.75 m`) with a 180° hip nose opening onto the plaza.
- **`ROULA 3` 45° inward hip narrowing (`+X`):** Narrows the plaza inward to create the wide `+X` side concrete deck with its **3 square seating/planter blocks**, low concrete retaining wall, and raised `+X` quarter extension (`2.00 m`).
- **West (`-X`) line:** Narrow outer roll-in ramp along the `MGEL` bowl climbing cleanly into the **`2.25 m` box quarter extension**, followed by the **iconic freestanding tapered vertical concrete wall** (`y = 1.65 → 4.65 m`, `0.92 → 0.34 m` trapezoidal thickness) with quarter on the left and bank on the right, the long `-X` concrete bank, and the **sweeping 90° curved corner bank** wrapping all the way around to the west hubba + corner concrete block.
- **North (`+Z`) raised street deck (`y = 1.65 m` → `0.65 m` plaza):** Four evenly spaced parallel down-lanes matching the satellite plan — **east down-hubba**, **two parallel square-tube handrails (with mid-bars)** over 5 concrete steps, and the **kinked west concrete hubba** with weathered rusty-steel angle coping — plus steel bollards lining the edge of the reddish-brown pedestrian plaza.
- **2014 surroundings:** Rising green grass hill behind `+X` with the classic 2014 ridge apartment block (no newer ribbed office building), big oak tree behind the bowls, and coarse grey-brown gravel border along `-Z`.

### 2. Skatepark de La Chapelle-Saint-Luc — `X ∈ [-39.5, -20.0], Z ∈ [-24.5, +26.5]` (51 m tapered 3-level street plaza)
- **Exact 9-vertex tapered footprint** matching OSM `WAY 434862561`, satellite view, and 4 ground photos — descending across **3 stepped concrete levels** from the upper narrow tail (`y = 2.15 m`) down through the mid corridor (`y = 1.65 m`, flush with Troyes Bowl's perimeter deck) into the **sunken deeper wide end (`y = 0.85 m`)**, connected to Troyes Bowl via two concrete walkways.
- **Sunken deeper wide end (`-Z`, `y = 0.85 m`):**
  - Back wall: central **quarter pipe (`1.45 m` tall, `y = 0.85 → 2.30 m`)** flanked by **sloped banks on both left and right** with the **concrete bench on top of the quarter deck**.
  - Right (`-X`) side: **big 90° corner hip (`1.40 m` tall)** facing straight into the deeper flatbottom.
  - Left (`+X`) side: angled corner bank, 4-step stairs, and side retaining bank.
- **Drop-down bank (`y = 1.65 → 0.85 m`):** Wide concrete slope + 4 stairs flanked by the **sloped coral-red hubba ledge** and the **stepped grey concrete hubba**.
- **Mid corridor (`y = 1.65 m → 2.15 m`):** Long coral-red sloped ledge, **1.2 m gap**, and **square coral-red manual block** with steel angle coping, opposite the stepped east retaining wall.
- **West straight edge:** **Three warm cream-beige concrete planter boxes** lined up cleanly (sandy soil, shrubs, slender young tree in the middle planter) + cream perimeter bench wall.
- **Tapered north tail (`+Z`, `y = 2.15 m`):** Diagonal east retaining wall with roll-through opening to Troyes Bowl, **third coral-red block**, turnaround bank, and rust-brown Corten light poles.

## Photo-Matched PBR Textures (`generate_textures.py`)
12 custom 1024×1024 HDRP PBR texture sets (`*_albedo.png`, `*_normal.png`, `*_hdrp_maskmap.png` — contact sheet at `output/textures_preview.png`):
- `bowl_concrete`, `bowl_flatbottom`, `bowl_wall_concrete`, `deck_concrete`
- `chapelle_concrete`, `chapelle_red_ledge`, `chapelle_planter_cream`
- `coping_steel`, `hubba_rust_steel`, `plaza_red_paving`, `gravel_border`, `troyes_stucco`
- Shared grass, asphalt, bark, foliage, and 360° skybox fall back automatically to `Assets/BockenemSkatepark/output/textures/`.
- Original third-party graffiti artwork is intentionally not reproduced.

## Geometry & Verification
- `1,341` closed convex solids (**100% positive signed volume**, `normal_agree == 1.00`), X-mirrored OBJ/GLB export.
- `96` grind splines (`output/grind_splines.json`) verified within **≤ 0.01 cm** of actual coping/rail/ledge geometry.

## Building in Unity `2022.3.5f1` (HDRP)
```powershell
cd mods/troyes-bowl-2014
python generate_park.py
```
Copy `unity-package/Editor/` → `Assets/TroyesBowl2014/Editor/` and `output/` → `Assets/TroyesBowl2014/output/`, then run **Tools → BMX Streets → Troyes Bowl 2014 → Build All (Setup + Bake + Export)** (or `-executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll`).

*Note: `TroyesBowl2014Builder.cs` has not yet been compiled in Unity on the gaming PC.*
