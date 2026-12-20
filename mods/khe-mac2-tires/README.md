# LIF NBD 20×2.30" Blackwall BMX Tire Pack

Photo-matched 1:1 recreation of the classic 20×2.30" fast-rolling Blackwall park/street BMX tire on the official MashBox SDK **`MG_Tire`** pipeline (Blackwall-only release).

## Official `MG_Tire` Build Specs
- **Item (1 Prefab + 1 Transparent Shop Icon):** `BMX_Tire_LIF_NBD_Black` (`BMX_Tire_LIF_NBD_Black_Icon.png`, 256×256)
- **Mesh:** `BMX_Tire_LIF_NBD.fbx` (`64×24`, `1,749` Unity verts `<= 2,000` SDK cap, `3,072` tris, root `MeshFilter` + `MeshRenderer` with 0 children, 3 UV channels: `map1` with integer `U ∈ [0..17]` super-periods × 4 = `68` exact MAC2+ feather-wing tread cycles zero-seam wrapping, `Sticker` upper-sidewall UV1 aspect-corrected strip upright L→R on both flanks, `Inside` UV2 strictly in `v ∈ [0.05..0.20]` outside `InsideTireMask.png` alpha band)
- **Tread & Rubber (AAA v2):** Narrow fast-rolling continuous central spine (`~14.8%` tread width) split dead-center by a crisp hairline mold groove with tight `~28.5°` inward chevron cuts, clean stepped longitudinal flanking channels with iconic inner hooks, tightly-packed 68-cycle parallel `~28.5°` swept-back primary + bridged secondary feather-wing ribs (`24.44 mm` pitch, `1.62×` denser than v1) with compact outer shoulder Y-forks and fine regular notched edge lip, velvety matte vulcanized charcoal-black rubber micro-grain, subtle periodic high-TPI diagonal nylon casing weave, dark-on-dark embossed molded sidewall lettering (`20 x 2.30   MAX 110 PSI   LIF NBD`, upright L→R on both flanks), and crisp raised circumferential bead-seat molding rib
- **Sidewall Graphic:** Single slim curved upper-sidewall hotpatch ribbon tucked just beneath the tread shoulder — 4 supersampled analytical-SDF anti-aliased tapered warm-orange (`#E87E24`) speed-wing stripes, bold white **`LIF`** + thin light-silver **`BIKES`**, slanted warm-orange/white geometric **`[L]`** monogram badge, bold white **`NBD`** + thin light-silver **`+`**, and mirrored 4-stripe warm-orange speed wings
- **Textures:** BM `256px`, SidewallMask `256px`, NM `512px`, MM `512px` (`R=0`, `B=0`, steep trench AO, dent-free), Sticker `512×512` RGBA (2× vertical supersampled SDF & JFA-dilated), empty `4×4` transparent black RGBA
- **Generator:** [`generate_lif_nbd_tires.py`](generate_lif_nbd_tires.py)
- **Unity Builder:** [`unity-package/Editor/LifNbdTiresPackBuilder.cs`](unity-package/Editor/LifNbdTiresPackBuilder.cs)
- **mod.io Docs:** [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md)

*(Legacy `generate_tire.py` is kept only for historical reference. The old `luuke42parts` bundle folder in-game is intentionally left intact so `Stolen_ETrain` frames remain available.)*
