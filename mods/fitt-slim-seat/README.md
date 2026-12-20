# Fitt Slim Pivotal BMX Seat Pack (BMX Streets / MashBox SDK)

Photo-matched Blender 5.3 + Unity `2022.3.62f2` HDRP recreation of the ultra-slim **Fitt Slim** Pivotal BMX saddle (`BMX_Seat_Fitt_Slim_Black`, pack `FittSlimSeatPack`).

## Highlights
- **Base Mesh Adaptation:** Preserves the official MashBox SDK Pivotal underside mounting cradle & ribs (`BMX_Seat_Vanilla_Bean.fbx`, exact seatpost contact `Y_min = -0.0365 m`, bolt axis `X=0, Z=0`) wrapped in a sculpted AAA ultra-slim Fit ECCD outer shell (`227.2 × 116.7 × 42.0 mm`, `4,038` Blender verts / `4,269` Unity imported verts, `7,686` tris).
- **Material & Branding:**
  - Deep matte fine-weave Kevlar / micro-canvas cover (`#131416`, HDRP smoothness `~0.13`, zero gloss)
  - True 3D beveled satin-matte molded plastic lower bumper rim (`smoothness ~0.32`)
  - Flush sewn-in antique-gold woven emblem patch (`FITT` geometric key-shield + `EST. 2000`) centered across a 3D recessed longitudinal pivotal bolt access slit (`metallic ~0.42`, `smoothness ~0.48`)
  - Tone-on-tone black-on-black satin-stitch embroidered cursive **`Fittbikes`** script on **both** left and right flanks, reading upright L→R cleanly on each side (`smoothness ~0.45` vs matte Kevlar `~0.13`)
- **SDK Budget & Validation:** `MGShaders/HDRP/Lit/MG_Vehicle`, `1` material, `1` renderer, `512/512/512` textures (`0.665 MB <= 1.0 MB`), **`ContentPackValidator: Errors=0, Warnings=0`**.

## Key Files
- Generator: `generate_fitt_slim_seat.py` (`fitt_slim_seat_master.blend`)
- Unity Builder: `unity-package/Editor/FittSlimSeatPackBuilder.cs` (mirrored to `MashBoxMapsProject/Assets/Editor/FittSlimSeatPackBuilder.cs`)
- Verification Renders: `output/fitt_slim_seat_gauntlet.png`, `output/hdrp_fitt_slim_seat_verify.png`, `output/hdrp_fitt_slim_seat_closeup.png`
- Release Bundle: `output/FittSlimSeatPack_modio_pc.zip`, `output/FittSlimSeatPack_cover_1920x1080.png`
