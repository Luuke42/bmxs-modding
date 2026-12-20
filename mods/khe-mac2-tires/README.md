# LIF NBD 20×2.30" BMX Tire Pack (ex-KHE MAC2+)

Repaired & rebranded replacement for the legacy `HDRP/Lit` KHE MAC2+ tires (which rendered pure white in BMX Streets due to wrong shader, single-UV 2K textures, and `3,977` verts > `2,000` SDK cap).

## Official `MG_Tire` Build Specs
- **Items:** `BMX_Tire_LIF_NBD_Black` (Blackwall) & `BMX_Tire_LIF_NBD_Tan` (Tanwall)
- **Mesh:** `BMX_Tire_LIF_NBD.fbx` (`64×20`, `1,344` verts `<= 2,000` cap, 3 UV channels: `map1`, `Sticker`, `Inside` outside `InsideTireMask.png` alpha band)
- **Textures:** BM `256px`, SidewallMask `256px`, NM `512px`, MM `512px` (`B=0`, dent-free), Sticker `512px` RGBA (JFA-dilated), empty `4×4` RGBA
- **Generator:** [`generate_lif_nbd_tires.py`](generate_lif_nbd_tires.py)
- **Unity Builder:** [`unity-package/Editor/LifNbdTiresPackBuilder.cs`](unity-package/Editor/LifNbdTiresPackBuilder.cs)
- **mod.io Docs:** [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md)

*(Legacy `generate_tire.py` is kept only for historical reference. The old `luuke42parts` bundle folder in-game is intentionally left intact so `Stolen_ETrain` frames remain available.)*
