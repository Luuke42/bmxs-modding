# Stoln E-Train 20.75" BMX Street Frame (`StolnETrainFramePack`)

Photorealistic **1:1 scale** chromoly street BMX frame mod for **BMX Streets**, modeled in **Blender 5.3** and built/validated for **Unity `2022.3.62f2` HDRP** (`MashBox SDK`, `ContentPackValidator`: **0 Errors, 0 Warnings**) against 8 real-world owner reference photos (`references/user_ref01`–`user_ref08`).

![Stoln E-Train Mod.io Cover](output/StolnETrainFramePack_cover_1920x1080.png)

## Included Items (2 Gloss Automotive Clearcoat Colorways + 2 Shop Icons)
1. **`BMX_Frame_Stoln_ETrain_Turquoise`** (`icons/BMX_Frame_Stoln_ETrain_Turquoise_Icon.png`) — Glossy Tiffany / Mint Cyan automotive clearcoat (`#7EDACA`, using the official MashBox SDK `Turquoise` color token for `0 Errors / 0 Warnings` validation & proper garage swatch) with dark recessed `"S"` cutout, side gyro holes, raw CNC Spanish BB lip, and dark stainless M6 clamp binder bolt.
2. **`BMX_Frame_Stoln_ETrain_White`** (`icons/BMX_Frame_Stoln_ETrain_White_Icon.png`) — Crisp Glossy Pure Automotive White (`#F2F4F1`, clean stickerless build matching `user_ref01`–`user_ref08`).

## Photo-Matched 3D Hardware Features
- **Hourglass-Machined Integrated Headtube (117 mm):** Flared Campy 45°/45° upper (~46.4 mm OD) & lower (~48.8 mm OD) bearing cups with a gently waisted center barrel (~41.2 mm OD) and chamfered rims.
- **True 3D Cut-Through Classic Serif `"S"`:** Genuinely pierced through the ~2.5 mm front headtube wall with beveled painted rims, shadowed cut wall depth, and a 360° dark recessed inner steerer backdrop (zero Z-fighting).
- **Dual Vertical Side Gyro-Tab Holes:** Two vertically aligned recessed dark M4 gyro-tab bores on both the left and right sides of the headtube near the top-tube gusset (`user_ref05`, `user_ref06`).
- **Wrap-Around TT & DT Gussets + 3 Hollow Tubular Brake-Cable Guides:** Sculpted external wrap-around top-tube and lower down-tube gussets, plus 3 evenly spaced hollow beveled cylindrical brake-cable guides underneath the top tube (`user_ref05`–`user_ref08`).
- **Signature Forward-Facing Investment-Cast Integrated Seat Clamp:** One-piece blended collar with a front-facing pinch slot, rounded forward ears, and a dark stainless M6 socket-head hex binder bolt (`user_ref01`, `user_ref08`).
- **Seamless S-Bend Rear Triangle, Spanish BB & 13 Saddle-Mitered 3D TIG Welds:** Continuously lofted cubic-Bezier S-bend chainstays and seatstays (`>= 24–32` radial segs, zero kinked joints), tubular seatstay & chainstay bridges, seatstay U-brake bosses, beveled 5.6 mm 14 mm dropouts (110 mm spacing), externally machined 73.0 mm Spanish BB shell, and saddle-mitered 3D TIG weld beads at every tube junction.
- **Anti-Shimmer Automotive Clearcoat:** Noise-free normal & HDRP mask maps with calibrated `MG_Vehicle` smoothness and Geometric Specular AA enabled so edges remain calm with zero sparkling when rotating.

## Exact 20.75" Street Geometry

| Specification | Measurement |
| :--- | :--- |
| **Effective Top Tube** | `20.75"` (`527.1 mm`) |
| **Head Tube Angle** | `74.5°` |
| **Seat Tube Angle** | `71.0°` |
| **Chainstay Length** | `13.75"` (`349.3 mm`, generous 2.40" tire clearance) |
| **Bottom Bracket Height** | `11.75"` (`298.5 mm`, Spanish BB `73.0 mm` shell) |
| **Head Tube Length** | `117 mm` (Integrated Campy 45°/45° hourglass) |
| **Standover Height** | `8.5"` (forward-facing integrated seat clamp) |
| **Dropout Spacing / Thickness** | `110 mm` inside-to-inside, `5.6 mm` thick, `14 mm` axle slot |

## Build Pipeline & Key Files
- **[`generate_stoln_etrain.py`](generate_stoln_etrain.py):** Blender 5.3 headless generator exporting:
  - `fbx/BMX_Frame_Stoln_ETrain.fbx` (`16,060` Blender verts / `11,711` polys -> `17,191` Unity verts / `23,119` tris, exact Unity Frame-Local Space pivot)
  - `textures/stoln_etrain_{cyan,white}_alb.png` (1024×1024 RGB), `stoln_etrain_nrm.png` (512×512 RGB), `stoln_etrain_mask.png` (256×256 RGBA)
  - `icons/BMX_Frame_Stoln_ETrain_{Turquoise,White}_Icon.png` (256×256 RGBA transparent)
  - `output/stoln_etrain_gauntlet.png` (6-panel visual verification sheet)
  - `output/StolnETrainFramePack_cover_1920x1080.png` (mod.io cover)
- **[`unity-package/Editor/StolnETrainBuilder.cs`](unity-package/Editor/StolnETrainBuilder.cs):** Mirrored byte-identically to `MashBoxMapsProject/Assets/Editor/StolnETrainBuilder.cs`. Stages assets, configures `MG_Vehicle` anti-shimmer materials, validates via `ContentPackValidator` (`Errors=0, Warnings=0`), builds Addressables into `output/StolnETrainFramePack/`, dual-installs to Steam & Documents, and renders `output/hdrp_stoln_etrain_preview.png` and `output/hdrp_stoln_etrain_details.png`.
- **[`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md):** Bilingual German + English mod.io listing description.
- **[`generate_frame.py`](generate_frame.py):** Legacy parametric OBJ/GLB prototype retained for reference.

## Installation (PC)
Extract `output/StolnETrainFramePack_modio_pc.zip` into either (or both):
- `C:\Program Files (x86)\Steam\steamapps\common\BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\StolnETrainFramePack\`
- `%USERPROFILE%\Documents\BMX Streets\Customization\StolnETrainFramePack\`

Then launch **BMX Streets** → Garage → **Frame** → **Stoln E-Train Turquoise** (Tiffany Cyan) or **Stoln E-Train White**.
