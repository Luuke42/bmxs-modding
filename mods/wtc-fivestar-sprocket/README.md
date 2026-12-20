# Me The Person Five Star 25T CNC BMX Sprocket Pack (BMX Streets / MashBox SDK)

Photo-matched Blender 5.3 + Unity `2022.3.62f2` HDRP recreation of the classic **Me The Person Five Star 25T** CNC 6061-T6 BMX sprocket pack (`MeThePersonFiveStarSprocketPack`), matched 1:1 to owner bike photography and official Five Star Deluxe 25T studio product references.

## Included Items (3 Colorways + 3 Transparent 256×256 Shop Icons)
- **`BMX_Sprocket_Me The Person_Five Star_Turquoise`** — Signature anodized metallic ocean-teal (`#148496`), matched 1:1 to the owner's mounted bike references
- **`BMX_Sprocket_Me The Person_Five Star_Black`** — Satin jet-black hard-anodized 6061-T6 (`#1D1F22`) with crisp bright laser-etched rim marks
- **`BMX_Sprocket_Me The Person_Five Star_Silver`** — Raw machined CNC 6061-T6 billet aluminum (`#C8CDD2`) with frosted dark laser-etched markings

## Highlights & Craftsmanship
- **Exact Stock BMX Streets Alignment:** Centered on the exact stock `BMX_Sprocket_Vanilla_Bean.fbx` chainline plane (`X_u = -0.00366 m`), `6.35 mm` CNC billet thickness (`X_u ∈ [-0.00684, -0.00049] m`), `102.0 mm` 25-tooth 1/8" outer diameter (`1.64 mm` beveled tooth tips, `3.60 mm` root shelf), and crank drive-bolt boss aligned directly on the `-Z` left crankarm axis.
- **Iconic 5-Star Converging Twin-Strut CNC Geometry:** 5 outward-tapering star-point pockets + 4 wide rounded sector windows + 1 continuous arched sector window wrapping smoothly around the machined horseshoe drive-bolt boss, all framed by true 3D 45° CNC chamfers on both faces, a machined circumferential outer step groove, and a 23.8 mm center spindle bore with an inset raw-machined 19 mm top-hat adapter collar.
- **Calm Anti-Shimmer Anodized PBR (`MG_Vehicle`):** 4×-supersampled 512×512 textures (`Albedo`, shared `Normal`, `MaskMap`), subtle concentric lathe micro-sheen, crisp curved laser-etched **`METHEPERSON // FIVE STAR  ★★★★★  6061 T6`** & **`25T`** marks reading upright L→R on both faces, `_ClearCoatEnabled = 0`, `_EnableGeometricSpecularAA = 1`.
- **Strict MashBox SDK Validation:** `0` children, `1` renderer, `1` material per item, **`2,112` Blender verts / `3,868` Unity verts (`<= 5,000` cap), `4,268` tris**, Unity bounds `6.35 × 101.94 × 101.74 mm`, `<= 512 px` slots (`<= 2.0 MB/item`), Addressables payload `1,072,582` bytes (`4` files; ZIP `889,052` bytes), **`ContentPackValidator: Errors=0, Warnings=0`**.

## Key Files
- Blender 5.3 Generator: `generate_wtc_fivestar.py`
- Unity `2022.3.62f2` Builder: `unity-package/Editor/WtcFiveStarSprocketBuilder.cs` (mirrored byte-identically to `MashBoxMapsProject/Assets/Editor/WtcFiveStarSprocketBuilder.cs`)
- Verification Renders: `output/wtc_fivestar_gauntlet.png`, `output/hdrp_wtc_fivestar_preview.png`, `output/hdrp_wtc_fivestar_closeup.png`
- Release Bundle: `output/MeThePersonFiveStarSprocketPack_modio_pc.zip`, `output/MeThePersonFiveStarSprocketPack_cover_1920x1080.png`
