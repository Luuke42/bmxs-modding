# Subrosa Pandora DTT 21.0" BMX Frame (`bmxs-modding`)

Photorealistic 1:1 **Subrosa Pandora DTT (Double Top Tube) 21.0"** BMX frame mod for **BMX Streets**, built procedurally in **Blender 5.3** and packaged via the **MashBox SDK** (Unity `2022.3.62f2` HDRP).

## Contents
- `generate_subrosa_dtt.py` — Parametric Blender 5.3 generator (exact Level Bike Space -> Frame-Local Space geometry, 13-hole 3D pierced gothic scrollwork chainstay bridge, 3D embossed HT crest, teardrop DT gusset, saddle-mitered TIG welds, 5 colorway 1024×1024 PBR textures, FBX export, 5 shop icons, 6-panel Gauntlet comparison sheet, and 1920×1080 mod.io cover).
- `unity-package/Editor/SubrosaPandoraDTTBuilder.cs` — Unity Editor batchmode builder (asset staging, `MG_Vehicle` material calibration, 10 exact MashBox SDK anchors, strict `ContentPackValidator` gate asserting `0 Errors, 0 Warnings`, Addressables export, BMX Streets installation, and calibrated HDRP preview rendering).
- `references/` — User reference photos (`31927.jpg`, `31926.jpg`, `31924.jpg`).
- `fbx/BMX_Frame_Subrosa_PandoraDTT.fbx` — Single clean frame mesh (`13,013` Unity verts, `17,992` tris).
- `textures/` — 5× `1024×1024` RGB albedos + shared `512×512` normal map + 2× `256×256` HDRP mask maps (`3.657 MB` total / `2.926 MB` est. bundle).
- `icons/` — 5 transparent `256×256` shop icons.
- `output/` — `gauntlet_sheet.png`, `hdrp_subrosa_dtt_preview.png`, `hdrp_subrosa_dtt_details.png`, `SubrosaPandoraDTT_cover_1920x1080.png`, `SubrosaPandoraDTT_modio_pc.zip`, and `SubrosaPandoraDTT/` Addressables bundle.
- `MODIO_DESCRIPTION.md` — English mod.io listing, geometry table, and installation guide.

## Rebuild Commands

### 1. Blender 5.3 Mesh, Textures, Icons, Gauntlet & Cover
```powershell
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --python "C:\Users\roese\Documents\Modding\bmxs-modding\mods\subrosa-pandora-dtt\generate_subrosa_dtt.py"
```

### 2. Unity 2022.3.62f2 Validation, Addressables Build, Install & HDRP Renders
```powershell
$p = Start-Process -FilePath "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -ArgumentList "-batchmode","-quit","-projectPath","C:\Users\roese\Documents\Modding\MashBoxMapsProject","-executeMethod","Luuke42.SubrosaPandoraDTT.Editor.SubrosaPandoraDTTBuilder.BuildAndExportAll","-logFile","C:\Users\roese\Documents\Modding\MashBoxMapsProject\LocalMapBuilds\unity_subrosa_dtt.log" -PassThru
$p.WaitForExit()
Write-Host "ExitCode=$($p.ExitCode)"
```
