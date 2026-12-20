# Mr. Wilson Skatehalle Kassel — BMX Streets HDRP Custom Map

1:1 CAD-matched and photo-matched AAA indoor **BMX Streets** custom map recreation of **Mr. Wilson Skatehalle Kassel** (Germany), built with **Blender 5.3** / procedural Python (`generate_textures.py` + `generate_park.py`) and **Unity `2022.3.62f2` HDRP + MashBox SDK** (`MrWilsonHdrpMapBuilder.cs`).

- **Bundle name:** `mr wilson skatehalle`
- **Indoor Hall Dimensions (CAD 1:1, indoor hall ONLY — ZERO outdoor area):** `20.80 m` wide (`X ∈ [-10.40, +10.40]`) × `60.0–64.0 m` long (`Z = -31.0` South Bowl Back Wall → `+29.0` NE Entrance Doors / `+33.0` Slanted NW Corner), `9` structural bays (`6.67 m` pitch), `6.80 m` eave / `9.00 m` ridge.
- **Architecture & Ceiling:** Exposed dark industrial steel Warren roof trusses, longitudinal purlins, central glazed ridge skylight, **22 glowing rectangular LED high-bay ceiling panels** (zero green ceiling net), tall East frosted `Glasbausteine` bay windows (`+X`), built-in West clubhouse rooms & wooden spectator mezzanine (`-X`), and a high olive-green `ABUS 10000 kp` overhead bridge crane over the bowl.
- **CAD Rules Verified:** ZERO outdoor area, EVERY triangle-marked CAD surface built as a smooth **BANK**, EVERY tick-marked CAD edge built as a smooth **concave quarterpipe / transition**, **ZERO spines** anywhere in the hall, **ZERO green ceiling net**, and real concave multi-lobe concrete bowl with **circular central volcano/mound bump**.
- **Geometry:** `129,351` vertices / `144,216` triangles merged into `30` crisp material draw batches (`240 × 192` high-resolution concave concrete bowl + volcano mesh; `>= 24–32` smooth segments on all curves & pool coping).
- **Grind Splines:** `133` grindable coping, ledge, rail & closed-loop bowl coping `CapsuleCollider`s (`BMX_GrindMetal.physicMaterial`, verified `max_err = 3.51 cm`).
- **Textures & Decals:** `21` 2K/1K Linear-HDRP PBR material sets + `19` forward-oriented (unmirrored L→R) reference murals, skate banners & clubhouse signs + `1` indoor HDRI cubemap.
- **Validation:** `MapContentPackValidator` passed with **`Errors=0, Warnings=0`**, `MissingScripts=0`, official `MG_Lit_Basic` / `MG_Lit_Basic_AlphaClip` MashBox SDK shaders enforced.

## 5 Rideable Indoor Zones

1. **Zone 1 (`Z = +20.5 .. +33.0`, North Entry & Turnaround):** Slanted North wall, NW corner staircase, NE double entrance doors with closed vestibule, sweeping NW turnaround deck with slanted ledge & triangle kicker bank, and tall `2.10 m` NE birch quarterpipe.
2. **Zone 2 (`Z = +4.2 .. +21.5`, Street Plaza & East Wallride):** Elevated `0.85 m` birch street deck, crisp 5-stair set, sleek sloped steel down-rail, low tapered left kerb & triangle banks, left sweeping quarterpipe, long kinked sloped birch down-hubba ledge with dark-steel grind coping, wide East slope bank, SE curved transition, and seamless wavy East-wall birch quarterpipe featuring the signature `4.56 m` tall narrow vertical wooden wallride extension between two tall frosted bay windows.
3. **Zone 3 (`Z = -11.6 .. +4.7`, West Clubhouse, Bühne & Mid-East Multi-Bank Funbox):** Built-in West clubhouse rooms (`Lager ~53 m²`, `Treppenhaus ~10 m²`, `WC 2.5 m²`, `Jugendraum ~105 m²`, `Shop ~12 m²`, `Theke ~15 m²`) with upper wooden mezzanine railing & skate banners, rideable West deck with CAD triangle banks, `Bühne ~12 m²` stage manual pad, and large Mid-East multi-bank pyramid funbox with banks on all triangle faces, center flat-to-down rail, stepped manual hubba & East wall bank (**ZERO spine**).
4. **Zone 4 (`Z = -19.2 .. -11.6`, South Banks & Transitions):** Exact CAD 4-bay approach rising smoothly to the `1.85 m` bowl deck: West large triangle bank, Center-West concave birch quarterpipe transition, Center-East large triangle bank, East concave birch quarterpipe transition, and East doorway corner staircase.
5. **Zone 5 (`Z = -31.0 .. -18.2`, Organic Concave Concrete Bowl & Central Volcano):** Hand-troweled light-grey concave concrete bowl matched 1:1 to the CAD outline: dual West lobes separated by the protruding peninsula hip with flush curved `0.14 m` black-and-white checkered ceramic pool tile band & nose medallion, sweeping deep East pocket, smooth circular `4.10 m` diameter central volcano/mound bump rising from the flatbottom, `3.10 m` concrete tombstone extension, continuous 24-segment round steel pool coping, 64-block historic dentil cornice, `BUILD RAMPS NOT BOMBS` mural & bowl-corner sofas.

## Local PC Installation (BMX Streets)

Extract `output/MrWilsonSkatehalle_modio_pc.zip` (or copy `mr wilson skatehalle`, `mr wilson skatehalle.bundle`, `mr wilson skatehalle.manifest`, and `Mr. Wilson Skatehalle.png`) into:

```text
%USERPROFILE%\Documents\BMX Streets\Maps\MrWilsonSkatehalle\
```

## Regenerating Assets & Rebuilding in Unity

1. **Regenerate PBR textures & graphic decals (Blender 5.3 Python):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" .\generate_textures.py
   ```
2. **Regenerate 3D skatehall OBJ, blueprint & grind splines (Blender 5.3 Python):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" .\generate_park.py
   ```
3. **Build HDRP Scene, Render 7 Verification Views + Cover, Validate & Package in Unity `2022.3.62f2`:**
   Sync `unity-package/Editor/MrWilsonHdrpMapBuilder.cs` into `Assets/Editor/` of `MashBoxMapsProject`, then run:
   ```powershell
   & "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -batchmode -quit -projectPath "C:\Users\roese\Documents\Modding\MashBoxMapsProject" -executeMethod Luuke42.MrWilsonSkatehalle.Editor.MrWilsonHdrpMapBuilder.BuildAndInstallAll
   ```
4. **Re-export Viewer GLB (Blender 5.3):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python "..\..\viewer\export_viewer_assets.py" -- --only=mr_wilson
   ```

## License

Licensed under **CC BY 4.0** (attribution to **Luuke42** required — see repository `LICENSE` and `CREDITS.md`).
