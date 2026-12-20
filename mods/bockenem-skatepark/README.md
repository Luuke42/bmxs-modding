# Skatepark Bockenem (Germany) — BMX Streets Custom Map (Mod.io ID `6601855`)

**Real-world location:** Kinder- und Jugendtreff „Konfetti“, Karl-Binder-Straße 6, 31167 Bockenem, Lower Saxony, Germany.  
**Obstacles:** Photo-matched 1:1 precast concrete **Populär** skatepark elements on fine dark speckled municipal asphalt (`#4C4E52`), plus the hidden **Waldbad Bockenem** drained outdoor pool and **Forest Miniramp** clearing.

---

## Recreated Obstacles & AAA Photo-Matched Details

1. **Fine Dark Speckled Municipal Asphalt Pad (`#4C4E52`)** (`~30m × 20m`):
   - 2K crushed-granite micro-aggregate PBR texture set (`asphalt_albedo/normal/hdrp_maskmap.png`) with subtle bitumen longitudinal seams.
2. **North Populär Concrete Bank / Roll-in Ramp**:
   - `3.9m` wide × `1.73m` tall (scaled `1.15x`) smooth warm-grey precast concrete (`#CFCBC2`) with beveled blue-grey galvanized steel ground toe-plate, authentic butterfly-BMX side graffiti, and 3-sided galvanized **square-tube** safety guardrail.
3. **South Populär Concrete Quarter Pipe** (1:1 matched to `user_ref01` & `user_ref02`):
   - `3.16m` wide × `1.73m` tall bright warm-grey smooth precast concrete (`#CFCBC2`) with dedicated 2K unique-UV hero PBR texture (`quarter_concrete_*`), subtle faded pink/red ghost graffiti outlines on the transition, tiny red-white TÜV/DIN corner sticker at top-left, 3D diagonal precast mold seams, 24-segment recessed crane-lifting anchor pits (`Transportanker`) on both side cheeks, beveled blue-grey galvanized ground toe-plate & deck lip trim, 24-segment steel coping, and 3-sided galvanized **square-tube** multi-bay safety railing with slotted side-return panels.
4. **Central Populär Funbox / Pyramid with Hubba & 3-Stair** (`user_ref01`):
   - North & South concrete banks + West hipped pyramid with mitered beveled blue-grey steel ground toe-plates and crisp precast concrete module joint seams.
   - East up-flat-down concrete Hubba ledge wrapped in crisp 90° flat galvanized steel L-angle edges + authentic orange *populär* logo stencil.
   - East 3-stair concrete set + steeper north-facing roll-in bank + EN 840 green 240L wheelie bin.
5. **West Porous Concrete Curb / Manual Pad** (`user_ref03`):
   - 2-segment porous aggregate precast concrete manual pad (`4.37m × 0.98m × 0.345m`) with unique-UV PBR texture (`curb_concrete_*`: lengthwise dark rubber BMX tire wear tracks on matte top, porous air-void pinholes, and subtle bottom dampness/moss).
   - Full 4-sided perimeter `48×48mm` galvanized L-angle iron coping (`Winkelstahl`) with crisp **45°-mitered corner welds**, subtle amber surface rust on corner welds, and bright satin-metallic grind wear along the beveled outer arris (`curb_angle_steel_*`).
6. **West Galvanized Square Flatbar Rail & Dual Mobile Kickers**:
   - `5.06m` square-tube 4-leg flatbar rail + two red/black Populär steel-frame mobile kickers (one beside the roll-in, one beside the quarter).
7. **Surrounding Bockenem Scenery, Waldbad Pool & Forest Miniramp**:
   - **Jugendtreff „Konfetti“** two-story building (mahogany-chestnut vertical wood cladding + 3D battens, white plastered ground floor, recessed dark-green framed windows cleanly fixed with zero floating/Z-fighting, porch canopy, balcony railing, exterior steel stairs, red-tile roof & gutters).
   - **RAL 6005 Dark-Green Doppelstabmattenzaun** perimeter fencing with galvanized steel pedestrian gate (square-tube frame, wire-grid infill, lock box & lever handle) on the South-East perimeter.
   - **Dedicated AAA Blender 5.3 Norway Spruce (`Fichten`)** trees (`bockenem_spruce_a.fbx` & `bockenem_spruce_b.fbx`, 24-seg fluted trunks, 19–20 drooping needle bough whorls, 2K dark spruce PBR textures) framing the quarterpipe & park, plus European broadleaf trees and climbing fence ivy.
   - **Hidden Waldbad Bockenem Freibad Pool** behind the West privacy hedge (drained dumbbell pool with cobalt mosaic tiles, mellow BMX transitions, 1m+3m diving tower, curved yellow slide, kiddie mini-bowl, Waldbad Kiosk & lifeguard tower).
   - **Hidden Forest Miniramp** in the NW forest clearing (dark-wood miniramp with spine, wobbel, deck railings & steel coping).

---

## Build & Export Pipeline (Blender 5.3 + Unity `2022.3.62f2` HDRP / MashBox SDK)

1. **Generate base layout (if `layout.json` changed):** `python generate_park.py`
2. **Run AAA Blender 5.3 upgrade pipeline:**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python blender_upgrade_bockenem.py
   ```
   Builds dedicated Bockenem Norway Spruce FBXs (`output/foliage/bockenem_spruce_{a,b}.fbx`), bakes all 2K PBR texture suites (`output/textures/`), upgrades geometry & unique UVs, and exports `output/bockenem_skatepark.obj` + `output/bockenem_skatepark.glb`.
3. **Sync `output/` to Unity (`MashBoxMapsProject/Assets/BockenemSkatepark/output/`)** and keep `unity-package/Editor/BockenemMapBuilder.cs` & `BockenemFreibadMapBuilder.cs` synced with `MashBoxMapsProject/Assets/Editor/`.
4. **Build, validate (`Errors=0, Warnings=0`), render HDRP verification views & install all 3 maps in Unity `2022.3.62f2` HDRP (NO `-nographics`!):**
   ```powershell
   & "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -batchmode -quit `
     -projectPath "C:\Users\roese\Documents\Modding\MashBoxMapsProject" `
     -executeMethod Luuke42.BockenemSkatepark.Editor.BockenemFreibadMapBuilder.BuildAndInstallAll `
     -logFile "C:\Users\roese\Documents\Modding\MashBoxMapsProject\LocalMapBuilds\unity_bockenem_build.log"
   ```
   Installs directly into:
   - `Documents\BMX Streets\Maps\BockenemSkatepark\` (`Bockenem Skatepark.bundle`, `.manifest`, `.png` — Mod.io ID `6601855`)
   - `Documents\BMX Streets\Maps\WaldbadPool\` (`Waldbad Pool.bundle`, `.manifest`, `.png`)
   - `Documents\BMX Streets\Maps\ForestMiniramp\` (`Forest Miniramp.bundle`, `.manifest`, `.png`)
5. **Mod.io PC ZIP packages:** `output/BockenemSkatepark_modio_pc.zip` (plus standalone `WaldbadPool_modio_pc.zip` & `ForestMiniramp_modio_pc.zip`). See [`XBOX_PS5_RELEASE_GUIDE.md`](XBOX_PS5_RELEASE_GUIDE.md) for cross-platform Xbox/PS5 MashBox SDK publishing.
