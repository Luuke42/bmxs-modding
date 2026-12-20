# Classic 25T CNC Sprockets Pack (`ClassicSprocketsPack`) — BMX Streets / MashBox SDK

Photorealistic Blender 5.3 + Unity `2022.3.62f2` HDRP recreation of **4 iconic 25T 6061-T6 CNC BMX sprockets** across **2 official SDK finishes (`Black` & `Silver`)** — **8 items + 8 transparent 512×512 shop icons**, photo-matched 1:1 to real reference hardware and validated cleanly with the MashBox SDK (`ContentPackValidator`: **`Errors=0, Warnings=0`**).

## Included Items (8 Prefabs + 8 Transparent 512×512 Shop Icons)
1. **`BMX_Sprocket_Fend_Omicron_Black`** & **`BMX_Sprocket_Fend_Omicron_Silver`**
   - 25T bolt-drive CNC hexagram sprocket with flared 12 & 6 o'clock solid panels carrying 180°-symmetric hand-drawn **`FEND`** lettering, horizontal 3 o'clock crankarm drive-bolt stadium slot, 9 o'clock wide rounded window, and 6 outer rounded triangles (`3,842` Unity verts / `4,064` tris).
2. **`BMX_Sprocket_Hero_Baseline_Black`** & **`BMX_Sprocket_Hero_Baseline_Silver`**
   - 25T slim-rim bolt-drive CNC sprocket with tall vertical rounded-rectangle cutouts at 12 & 6 o'clock, solid reinforced 3 o'clock crank-drive boss with oval drive-bolt hole and crisp **`>>`** double-chevron mark, **`BASELINE`** rectangular outline laser etch along the lower-left spoke, and **raw silver CNC-chamfered tooth tips on the Black colorway** (`3,940` Unity verts / `4,192` tris).
3. **`BMX_Sprocket_Snafo_Ola_Black`** & **`BMX_Sprocket_Snafo_Ola_Silver`**
   - 25T symmetric chunky-spoke hexagram spider with tall vertical stadium slots at 12 & 6 o'clock, 4 radial windows + 6 outer triangles, deep recessed outer rim shelf, beveled spokes, and thick circular CNC hub collar with **`SNAFO`** at 12 o'clock and **`25`** at ~7:30 (`3,842` Unity verts / `4,064` tris).
4. **`BMX_Sprocket_Unite_Rotary_Black`** & **`BMX_Sprocket_Unite_Rotary_Silver`**
   - 25T tri-rotor 3-spoke CNC sprocket with 3 thick radial spokes at 12/4/8 o'clock milled with central radial stadium slots, 3 huge open D-shaped windows at 2/6/10 o'clock, wide step-beveled outer rim, and curved tone-on-tone engraved **`UNITE ROTARY 25T`** above the 12 o'clock spoke (`3,314` Unity verts / `3,576` tris).

## Technical Highlights & Budgets
- **Exact Stock BMX Streets Chainline & Fit:** All 4 sprockets share exact stock chainline alignment (`X_u = -0.00366 m`), `6.35 mm` CNC 6061-T6 plate thickness (`X_u ∈ [-0.00684, -0.00049] m`), `102.0 mm` 25T 1/8" outer diameter (`101.94 × 101.74 mm` bounds), and a `23.8 mm` center bore with an inset raw-machined `19 mm` top-hat spindle adapter collar that hugs the vanilla BB spindle with zero clipping against stock crankarms.
- **True 3D CNC Geometry:** 45° CNC chamfers on both faces of every spoke, cutout, bolt slot, center bore, and circumferential outer step groove; strictly `<= 5,000` Unity verts per mesh (`3,314–3,940` verts), `0` child objects, `1` renderer, `1` material per prefab.
- **Anti-Shimmer PBR (`MG_Vehicle`) & SDK Texture Compliance:** Per-design `512×512` RGB Albedo (`8` maps), `512×512` RGB Normal (`4` shared design maps), and `256×256` RGBA MaskMap (`8` maps) — strictly obeying `BMX_Sprocket`'s SDK `MaxSize = 512` slot cap while preserving full `512×512` texel density per sprocket (`uniqueTexMB = 2.660 MB <= 4.00 MB`, `estBundleMB = 2.128 MB <= 3.00 MB`, `_ClearCoatEnabled = 0`, `_EnableGeometricSpecularAA = 1`).
- **MashBox SDK Validation:** **`ContentPackValidator: Errors=0, Warnings=0`**.

## Key Files
- Blender 5.3 Generator & Master Scene: `generate_classic_sprockets.py`, `classic_sprockets_master.blend`
- Unity `2022.3.62f2` Builder (SHA256-synced): `unity-package/Editor/ClassicSprocketsPackBuilder.cs` ↔ `MashBoxMapsProject/Assets/Editor/ClassicSprocketsPackBuilder.cs`
- Source Assets: `fbx/` (4 shared design FBXs), `textures/` (20 PBR maps), `icons/` (8 × 512×512 transparent RGBA icons)
- Verification Renders & Cover: `output/classic_sprockets_gauntlet.png`, `output/hdrp_classic_sprockets_preview.png`, `output/hdrp_classic_sprockets_closeup.png`, `output/ClassicSprocketsPack_cover_1920x1080.png`
- Release Package: `output/ClassicSprocketsPack_modio_pc.zip`
