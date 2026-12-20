# Luuke Flannel Shirts Pack (`LuukeFlannelPack`)

AAA Checkered Long-Sleeve Flannel Shirts Pack for **BMX Streets** (**8 items + 8 transparent 256×256 shop icons**), sculpted in **Blender 5.3** and packaged via the **MashBox SDK** (Unity `2022.3.62f2` HDRP, `ContentPackValidator: 0 Errors, 0 Warnings`) with genuine **native `MashBoxCloth` physics** across **both buttoned and open cuts** in **4 woven brushed-twill plaid colorways**.

## Included Items (8 Prefabs + 8 Transparent 256×256 Shop Icons)

### Buttoned Long-Sleeve Flannel (`FlannelClosed` — `ClothingClipType.LongSleeve` + `MashBoxCloth`)
| Prefab Name | Plaid Colorway | Reference / Details |
|---|---|---|
| `Human_Shirt_Luuke_Flannel_Blue` | Sky-Blue / Turquoise / Navy / Crisp White | Matched 1:1 to owner photo (`user_ref01`) |
| `Human_Shirt_Luuke_Flannel_Yellow` | Mustard-Yellow / Charcoal-Black / Cream-White | Matched 1:1 to owner photo (`user_ref02`) |
| `Human_Shirt_Luuke_Flannel_Red` | Crimson-Red / Jet-Black / Cream-White | Classic lumberjack woven twill plaid |
| `Human_Shirt_Luuke_Flannel_Green` | Deep Forest-Green / Midnight-Navy / Cream-White | Heritage tartan check plaid |

### Open Flannel over Crew-Neck Undershirt (`FlannelOpen` — `ClothingClipType.OpenFlannel` + `MashBoxCloth`)
Single merged 1-renderer / 1-material mesh with pinned crew-neck undershirt and billowing open front lapels with solid turned inner plaid facing:
| Prefab Name | Plaid Colorway | Undershirt |
|---|---|---|
| `Human_Shirt_Luuke_FlannelOpen_Blue` | Sky-Blue / Turquoise / Navy / Crisp White | Crisp White crew-neck tee |
| `Human_Shirt_Luuke_FlannelOpen_Yellow` | Mustard-Yellow / Charcoal-Black / Cream-White | Dark Charcoal-Grey crew-neck tee (matched 1:1 to `user_ref02`) |
| `Human_Shirt_Luuke_FlannelOpen_Red` | Crimson-Red / Jet-Black / Cream-White | Dark Charcoal-Grey crew-neck tee |
| `Human_Shirt_Luuke_FlannelOpen_Green` | Deep Forest-Green / Midnight-Navy / Cream-White | Dark Charcoal-Grey crew-neck tee |

## Architecture & Cloth Physics Highlights
- **Genuine Native `MashBoxCloth`:** Each prefab includes a `MashBoxCloth` component referencing a saved `MashBoxClothProfile` + baked vertex-red flutter channel on an independent readable mesh subasset (`_MGFlutterAmplitude` wired cleanly) and 10 fitted `ClothBoneCapsule` body/thigh/arm colliders.
- **Buttoned Cut (`FlannelClosed`):** Tailored 2-layer folded pointed collar + inner stand, stitched raised center placket with 6 sculpted 3D beveled buttons, twin buttoned chest flap pockets, back shoulder yoke with center box pleat, 32-segment long sleeves tapering into buttoned barrel cuffs, and curved shirt-tail hem with natural cloth drape & wind ripple on the lower torso/hem.
- **Open Cut (`FlannelOpen`):** Parted open front panels with solid turned inner plaid facing + 3D buttons stitched directly into cloth topology (zero floating buttons!), worn cleanly layered over a pinned ribbed crew-neck undershirt; open lapels, lower sides, and back hem billow freely in BMX riding wind without tearing or body penetration.
- **Shared Texture Budget Optimization:** 4 shared `1024×1024` woven 2/2 diagonal twill plaid albedos + 2 per-cut `512×512` normal maps + 2 per-cut `256×256` HDRP mask maps keep `estBundleMB` comfortably under the `3.00 MB` MashBox SDK pack limit.

## Regenerating & Building
1. Generate sculpted FBX meshes and woven twill PBR textures in Blender 5.3:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-exit-code 1 --python mods/luuke-flannel-shirts/generate_flannel_pack.py
   ```
2. Build, attach native `MashBoxCloth`, run the HDRP visual + live `MashBoxClothSession` wind-billow gauntlet, validate (`0 Errors, 0 Warnings`), and dual-install in Unity `2022.3.62f2`:
   ```powershell
   Start-Process -FilePath "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -ArgumentList "-batchmode","-quit","-projectPath","C:\Users\roese\Documents\Modding\MashBoxMapsProject","-executeMethod","Luuke42.Flannel.Editor.LuukeFlannelPackBuilder.BuildAndExportAll" -Wait -PassThru
   ```

See [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md) for bilingual mod.io listing copy.
