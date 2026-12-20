# DAB Safeshot (BSD Sureshot) 21.0" Blue BMX Frame (`DabSafeshotFramePack`)

Photorealistic **1:1 scale** chromoly trails/all-around BMX frame mod for **BMX Streets** (official vanilla BMX Streets brand **`DAB`** for BSD), modeled in **Blender 5.3** and built/validated for **Unity `2022.3.62f2` HDRP** (`MashBox SDK`, `ContentPackValidator`: **Errors=0, Warnings=0**) against the real-world reference photo (`references/user_ref01_bsd_sureshot_blue.jpg`).

![DAB Safeshot Mod.io Cover](output/DabSafeshotFramePack_cover_1920x1080.png)

## Included Item (+ 512×512 Transparent Studio Shop Icon)
- **`BMX_Frame_DAB_Safeshot_Blue`** (`icons/BMX_Frame_DAB_Safeshot_Blue_Icon.png`) — Clean stealth **deep dark navy-royal blue (dunkelblau) satin powder-coat** (`BASE_BLUE_SRGB = #122860`, calibrated to stay genuinely dark blue under bright outdoor BMX Streets HDRP sunlight and garage lighting) with zero stickers/decals, subtle tonal embossed `DAB` headtube badge & external downtube gusset stamp, raw CNC Mid BB bearing lips, subtle dropout axle-clamping wear, and black-oxide M6/M4 hardware.

## Film-Reference 3D Hardware Details
- **CNC Hourglass Integrated Headtube (`116 mm`):** Multi-stepped machined hourglass profile (`46.4 mm` upper cup, `41.4 mm` waist, `47.6 mm` lower cup) with chamfered Campy 45°/45° bearing seats, flush vanilla headset alignment, and a sculpted 3D curved headtube medallion with subtle tonal embossed `DAB` emblem.
- **External Weld-On TT & DT Gussets:** Sculpted wrap-around top-tube and downtube gussets welded cleanly to the outer headtube wall, featuring a subtle stamped/embossed `DAB` logo on the downtube gusset.
- **Externally-Machined Mid BB Shell (`73.0 mm`):** Waisted `48.6 mm` / `46.2 mm` OD Mid BB shell with chamfered `41.2 mm` ID raw CNC machined bearing seats and fish-mouth mitered tube junctions (zero bore poke-through).
- **Integrated Investment-Cast Seatpost Clamp:** One-piece sculpted collar blended atop the seat tube with rear-facing vertical pinch slot, rounded pinch ears, and black-oxide M6 socket-head binder bolt with 5 mm hex recess.
- **Brakeless Clean Rear Triangle & Curved Bridges (2.4" Tire Clearance):** 100% brakeless tapered seatstays and continuous S-bend chainstays (`>= 24`–`32` radial segments), forward-arched curved wishbone seatstay bridge & curved chainstay bridge verified programmatically + visually with stock BMX Streets vanilla 2.4" tires (`+37.8 mm` CS bridge / `+66.3 mm` SS bridge radial clearance).
- **Investment-Cast Dropouts & Integrated Chain Tensioner Boss:** Smooth rounded `6.4 mm` cast dropouts (`110 mm` inside spacing, open `14 mm` horizontal axle slot) with seamlessly ovalized stay sockets, circular TIG welds, subtle metallic axle-washer wear, and integrated rear chain tensioner bosses with black-oxide M4 grub screws.
- **17 Realistic 3D TIG Weld Beads:** Outward-verified saddle-mitered and circular 3D TIG weld beads with stack-of-dimes normal & AO depth at every tube junction.
- **Anti-Shimmer Satin Powder-Coat (`MG_Vehicle`):** Low-pass smoothed powder-coat micro-grain normal map, low painted metallic (`~0.085` so bright sky IBL never desaturates the deep dark blue), `_ClearCoatEnabled = 0`, `_EnableGeometricSpecularAA = 1`, and balanced satin smoothness (`~0.54`) so tubes stay calm with zero edge shimmering when rotating in the garage.

## Exact 21.0" BSD Sureshot Geometry

| Specification | Measurement |
| :--- | :--- |
| **Effective Top Tube** | `21.0"` (`533.4 mm`) |
| **Head Tube Angle** | `75.0°` |
| **Seat Tube Angle** | `71.0°` |
| **Chainstay Length** | `13.4"` (`340.4 mm`, generous 2.4" tire clearance) |
| **Standover Height** | `9.0"` (integrated investment-cast seatpost clamp) |
| **Bottom Bracket Height** | `11.5"` (`292.1 mm`, `73.0 mm` Mid BB shell) |
| **Head Tube Length** | `116 mm` (CNC hourglass integrated Campy 45°/45°) |
| **Dropout Spacing / Thickness** | `110 mm` inside-to-inside, `6.4 mm` investment-cast, `14 mm` axle slot |

## Build Metrics & Verification
- **Unity Mesh Budget:** `16,390` Unity vertices / `23,552` triangles (`<= 18,000` limit)
- **Texture & Bundle Budget:** `1.662 MB` total estimated textures (`1024×1024` RGB Albedo, `1024×1024` RGB Normal, `512×512` RGBA MaskMap) → **`1.330 MB` est. bundle** (`<= 3.00 MB` limit)
- **MashBox `ContentPackValidator`:** **`Errors=0, Warnings=0`**
- **Visual Verification Sheets:**
  - `output/dab_safeshot_gauntlet.png` — 6-panel Blender 5.3 silhouette & macro sheet
  - `output/hdrp_dab_safeshot_preview.png` — Unity HDRP studio + bright outdoor daylight (`95,000 lux` sun + bright sky IBL, `EV 13.5`) preview + full assembled vanilla bike-fit & 2.4" tire clearance check
  - `output/hdrp_dab_safeshot_details.png` — Unity HDRP 4-panel macro closeups (CNC headtube/gussets, Mid BB/CS bridge, investment-cast dropouts, integrated seat clamp/SS bridge)
  - `output/DabSafeshotFramePack_cover_1920x1080.png` — 1920×1080 mod.io studio cover

## Key Source & Pipeline Files
- [`generate_dab_safeshot.py`](generate_dab_safeshot.py) — Blender 5.3 headless generator producing `dab_safeshot_master.blend`, `fbx/BMX_Frame_DAB_Safeshot.fbx`, `textures/dab_safeshot_*.png`, `icons/BMX_Frame_DAB_Safeshot_Blue_Icon.png`, gauntlet, and cover.
- [`unity-package/Editor/DabSafeshotFrameBuilder.cs`](unity-package/Editor/DabSafeshotFrameBuilder.cs) — Byte-identical mirror of `MashBoxMapsProject/Assets/Editor/DabSafeshotFrameBuilder.cs` (stages assets, configures anti-shimmer `MG_Vehicle` material, validates `Errors=0 / Warnings=0`, builds Addressables, dual-installs, and renders HDRP previews).
- [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md) — Bilingual German & English mod.io listing copy.

## Installation (PC)
Extract `output/DabSafeshotFramePack_modio_pc.zip` so the `DabSafeshotFramePack/` folder is placed in:
- `C:\Program Files (x86)\Steam\steamapps\common\BMX Streets\BMX Streets_Data\StreamingAssets\Addressables\Customization\Local Custom\DabSafeshotFramePack\`
- `%USERPROFILE%\Documents\BMX Streets\Customization\DabSafeshotFramePack\`

Then launch **BMX Streets** → Garage → **Frame** → **DAB** → **Safeshot Blue**.
