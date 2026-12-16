# Troyes Bowl (2014) + Skatepark de La Chapelle-Saint-Luc — BMX Streets Map Mod

Dual-park BMX Streets custom map combining **Bowl de Troyes (2014)** and **Skatepark de La Chapelle-Saint-Luc** side by side with two flush concrete connecting walkways so riders can link both parks in a single session.

Built directly from the owner's 6 reference photos (3 angles of Troyes Bowl 2014 + 3 angles of La Chapelle-Saint-Luc; kept local-only and never committed) and OpenStreetMap footprints (`WAY 131879420` & `WAY 434862561`).

## Included Parks & Features

### 1. Bowl de Troyes (2014) — `X ∈ [-12.5, +12.5], Z ∈ [-19.0, +19.0]` (25 × 38 m)
- **Twin sunken half-bowls (`y = 0.00 m → 1.65 m`):** `MGEL` (`-X`) and `ROULA 3` (`+X`) half-bowls separated by a **dual-height central spine** (`1.25 m → 1.70 m`) with 180° rounded volcano noses on both ends.
- **Curved SW roll-in**, deep `-X` quarter stepping up into the **`2.25 m` box quarter extension**, and the **iconic freestanding tapered vertical concrete wall** (`y = 1.65 → 4.65 m`, `0.90 → 0.34 m` trapezoidal thickness) backed by a steep quarter on the left and bank on the right.
- **Raised central street plaza (`y = 0.65 m`):** Connected to the deep twin bowls via a rolled concrete step-down waterfall, flanked by the long `-X` concrete bank wrapping into a curved corner bank, and the raised `+X` side quarter extension (`y = 2.05 m`).
- **North raised street deck (`y = 1.65 m`):** Dropping `1.00 m` via the **kinked concrete hubba** (flat top → angled down-slope with rusty weathered steel angle coping), **5-step stairs with two parallel square-tube handrails** (with mid-bars), **east down-hubba**, and side bank.
- **2014 surroundings:** Low concrete retaining wall holding back the rising **green grass hill** on `+X` with the classic 2014 ridge apartment block (no newer ribbed office building), big oak tree behind the bowls, coarse grey-brown gravel border along `-Z`, and dark reddish-brown pedestrian plaza north of the stairs.

### 2. Skatepark de La Chapelle-Saint-Luc — `X ∈ [-40.5, -19.5], Z ∈ [-24.0, +26.5]` (51 m street plaza, flush at `y = 1.65 m`)
- Connected directly to Troyes Bowl via **two wide concrete walkways** (`X ∈ [-19.5, -12.5]`).
- **South wide end:** Crisp 4-sided **hip pyramid** (`+1.35 m`) beside a **curved quarter-pipe corner** (`+1.45 m`) with the cream concrete top viewing bench.
- **Center sloped bank & terrace (`+0.70 m`):** Signature **coral-red sloped-to-flat ledge**, **1.2 m gap**, and **coral-red manual block** with steel angle coping, opposite the **stepped grey concrete hubba** and 4-step north stairs.
- **West perimeter:** **Three warm cream-beige concrete planter boxes** in a line (sandy soil, shrubs, and the slender young tree in the middle planter) + cream concrete perimeter bench wall.
- **North half:** **Third coral-red flat ledge**, east retaining wall + mid quarter, north turnaround bank + cream corner block, and rust-brown Corten light poles.

## Photo-Matched PBR Textures (`generate_textures.py`)
12 custom 1024×1024 HDRP PBR texture sets (`*_albedo.png`, `*_normal.png`, `*_hdrp_maskmap.png` — contact sheet at `output/textures_preview.png`):
- `bowl_concrete`, `bowl_flatbottom`, `bowl_wall_concrete`, `deck_concrete`
- `chapelle_concrete`, `chapelle_red_ledge`, `chapelle_planter_cream`
- `coping_steel`, `hubba_rust_steel`, `plaza_red_paving`, `gravel_border`, `troyes_stucco`
- Shared grass, asphalt, bark, foliage, and 360° skybox automatically fall back to `Assets/BockenemSkatepark/output/textures/`.
- Original third-party graffiti artwork is intentionally not copied.

## Geometry & Verification
- `1,317` closed convex solids (**100% positive signed volume**, `normal_agree == 1.00`), X-mirrored OBJ/GLB export (`34,740` verts / `17,804` tris).
- `68` grind splines (`output/grind_splines.json`) across both parks verified within **≤ 0.01 cm** of actual coping/rail/ledge geometry.

## Regenerating & Building in Unity `2022.3.5f1` (HDRP)
```powershell
cd mods/troyes-bowl-2014
python generate_park.py
```
Copy `unity-package/Editor/` → `Assets/TroyesBowl2014/Editor/` and `output/` → `Assets/TroyesBowl2014/output/`, then run **Tools → BMX Streets → Troyes Bowl 2014 → Build All (Setup + Bake + Export)** (or `-executeMethod Luuke42.TroyesBowl2014.Editor.TroyesBowl2014Builder.BuildAll`).

*Note: `TroyesBowl2014Builder.cs` has not yet been compiled in Unity on the gaming PC.*
