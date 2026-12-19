# Fixie Track Parts Pack (Clean · Black / White / Dark Blue)

Decal-free **Fixie / Pursuit Track** bike parts pack for **BMX Streets** (12 items + 12 shop icons, **0 Errors, 0 Warnings** in MashBox SDK `ContentPackValidator`, **601,037 B** installed Addressables bundle).

## Contents
- `generate_fixie_parts.py` — Blender 5.3 procedural generator (clean solid finishes, raw brushed-silver dropouts & chamfers, 4 base FBXs with `axis_forward='Z', axis_up='Y'`, 12 icons, 1920×1080 trio cover).
- `unity-package/Editor/FixiePartsPackBuilder.cs` — Unity `2022.3.62f2` + MashBox SDK packer, validator, Addressables builder, installer & HDRP trio preview renderer.
- `MODIO_DESCRIPTION.md` — Copy-paste German/English mod.io metadata & 3-step publish guide.
- Installed locally at: `C:\Users\roese\Documents\BMX Streets\Customization\FixiePartsPack\`
- Staged in Unity at: `MashBoxMapsProject\Assets\Content\FixiePartsPack.asset`

## Build Metrics (v0.3.25)
| Base Mesh | Verts | Tris | Unity Z Bounds (m) | Texture Sizes (Alb / Nrm / Mask) |
| --- | ---: | ---: | --- | --- |
| `BMX_Frame_Fixie_Track` | 2,689 | 2,872 | `[-0.8749, +0.0252]` | `512 / 256 / 256` |
| `BMX_Forks_Fixie_Aero` | 747 | 768 | `[-0.0223, +0.0265]` | `256 / 128 / 128` |
| `BMX_Stem_Fixie_Track` | 1,217 | 992 | `[-0.0260, +0.0962]` | `256 / 128 / 128` |
| `BMX_Bars_Fixie_Riser` | 619 | 1,096 | `[-0.0330, +0.0157]` | `256 / 128 / 128` |

## Rebuild
```powershell
& 'C:\Program Files\Blender Foundation\Blender 5.3\blender.exe' --background --python-exit-code 1 --python generate_fixie_parts.py
```
Then run `Tools/Luuke42/Build Fixie Parts Pack` in Unity `2022.3.62f2` (`MashBoxMapsProject`).
