# Luuke Character Pack (`LuukeCharacter`)

Custom 9-item **Luuke** BMX Streets character pack built in **Blender 5.3** and packaged with the **MashBox SDK** (Unity `2022.3.62f2` HDRP, `ContentPackValidator: 0 Errors, 0 Warnings`).

## Included Items (9 Prefabs + 9 Transparent 256×256 Shop Icons)

| Slot | Prefab Name | Notes |
|---|---|---|
| Body | `Human_Body_Luuke_Athletic_Unique` | Official `SM_Body_01.fbx`, neck-seam color-matched fair skin |
| Bust | `Human_Bust_Luuke_Face_Unique` | 3D likeness morph of `Matt_Bust.fbx`, untouched 60-vert neck ring, 2× full-UV0 |
| Hat (Hair) | `Human_Hat_Luuke_Hair_Tan` | **Separate `Human_Hat` hair** (`disableFeatures = Hair`): sandy-blonde side-swept hair |
| Hat (Helmet) | `Human_Hat_TSG_Evolution_White` | Satin white TSG Evolution, true 3D recessed stadium vents, EPS liner, flush red straps |
| Hat (Helmet) | `Human_Hat_TSG_Evolution_Black` | Stealth matte-black TSG Evolution (`disableFeatures = Hair`) |
| Eyewear | `Human_Eyewear_Luuke_Glasses_Black` | Thin dark gunmetal rectangular-panto optical frames |
| Shirt | `Human_Shirt_Luuke_VNeck_White` | Tailored hip-length white V-neck tee + custom V-neck culling profile |
| Pants | `Human_Pants_Luuke_Jeans_Grey` | Washed light-ash-grey slim denim + 3D black leather belt, silver buckle & loops |
| Shoes | `Human_Shoes_Luuke_LowTop_Black` | Clean matte-black suede skate shoes + crisp white vulcanized midsole & heel stripe |

### Swapping Hair ↔ TSG Helmets in BMX Streets
`Human_Hat_Luuke_Hair_Tan`, `Human_Hat_TSG_Evolution_White`, and `Human_Hat_TSG_Evolution_Black` all live in the official **`Human_Hat`** slot with `ClothingClipSettings.disableFeatures = CharacterFeatureFlags.Hair`. In BMX Streets Character Customization, equip `Luuke_Hair_Tan` for the helmetless look or swap directly to `TSG_Evolution_White` / `TSG_Evolution_Black` with zero hair poke-through.

## Regenerating & Building
1. Generate all sculpted FBXs and PBR textures in Blender 5.3:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-exit-code 1 --python tools/generate_luuke_aaa_pack.py
   ```
2. Build, validate (`0 Errors, 0 Warnings`), render HDRP verification sheets & icons, and dual-install via Unity `2022.3.62f2`:
   ```powershell
   Start-Process -FilePath "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -ArgumentList "-batchmode","-quit","-projectPath","C:\Users\roese\Documents\Modding\MashBoxMapsProject","-executeMethod","Luuke42.Character.Editor.LuukeCharacterPackBuilder.BuildAndExportAll" -Wait -PassThru
   ```

See [`MODIO_DESCRIPTION.md`](MODIO_DESCRIPTION.md) for bilingual mod.io listing copy.
