# LIF NBD 20×2.30" Blackwall BMX Tire Pack

Photo-matched 1:1 recreation of the classic 20×2.30" fast-rolling Blackwall park/street BMX tire on the official MashBox SDK **`MG_Tire`** pipeline (Blackwall-only release).

## Official `MG_Tire` Build Specs
- **Item (1 Prefab + 1 Transparent Shop Icon):** `BMX_Tire_LIF_NBD_Black` (`BMX_Tire_LIF_NBD_Black_Icon.png`, 256×256)
- **Mesh:** `BMX_Tire_LIF_NBD.fbx` (`64×24`, `1,749` Unity verts `<= 2,000` SDK cap, `3,072` tris, root `MeshFilter` + `MeshRenderer` with 0 children, 3 UV channels: `map1` with integer `U ∈ [0..42]` zero-seam wrapping, `Sticker` upper-sidewall UV1 aspect-corrected strip upright L→R on both flanks, `Inside` UV2 strictly in `v ∈ [0.05..0.20]` outside `InsideTireMask.png` alpha band)
- **Tread & Rubber:** Fast-rolling continuous central spine with fine hairline mold groove and alternating triangular hook notches, stepped longitudinal flanking channels, directional swept-back V-chevron feather-wing ribs (alternating primary grooves with outer shoulder Y-forks + paired bridged secondary grooves), clean outer shoulder border lip, and deep matte vulcanized charcoal-black sidewall with circumferential rim-seat molding rib
- **Sidewall Graphic:** Single slim curved upper-sidewall hotpatch ribbon tucked just beneath the tread shoulder — 4 tapered warm-orange (`#E87E24`) speed-wing stripes, bold white **`LIF`** + thin light-silver **`BIKES`**, slanted warm-orange/white geometric **`[L]`** monogram badge, bold white **`NBD`** + thin light-silver **`+`**, and mirrored 4-stripe warm-orange speed wings
- **Textures:** BM `256px`, SidewallMask `256px`, NM `512px`, MM `512px` (`B=0`, dent-free), Sticker `512×512` RGBA (physical aspect-corrected & JFA-dilated), empty `4×4` transparent black RGBA
- **Generator:** [`generate_lif_nbd_tires.py`](generate_lif_nbd_tires.py)
- **Unity Builder:** [`unity-package/Editor/LifNbdTiresPackBuilder.cs`](unity-package/Editor/LifNbdTiresPackBuilder.cs)
- **mod.io Docs:** [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md)

*(Legacy `generate_tire.py` is kept only for historical reference. The old `luuke42parts` bundle folder in-game is intentionally left intact so `Stolen_ETrain` frames remain available.)*
