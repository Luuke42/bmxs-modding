# Mr. Wilson Skatehalle Kassel — BMX Streets HDRP Custom Map

Photo-matched 1:1 indoor BMX Streets custom map recreation of **Mr. Wilson Skatehalle Kassel** (Germany), built with **Blender 5.3** / procedural Python (`generate_textures.py` + `generate_park.py`) and **Unity `2022.3.62f2` HDRP + MashBox SDK** (`MrWilsonHdrpMapBuilder.cs`).

- **Bundle name:** `mr wilson skatehalle`
- **Dimensions:** `50.0 m × 16.0 m × 8.4 m` (`-Z` Entrance → `+Z` Sunken Concrete Bowl; `-X` West Glass-Block Wall, `+X` East Pipe/Gallery Wall)
- **Architecture & Roof:** Exposed full-span gusseted **Warren steel roof trusses**, longitudinal steel roof purlins, weathered industrial underside ceiling panels, bright glazed central ridge skylight with 3D steel glazing mullions (no ceiling safety netting, matching `ref02`–`ref05`), luminous West `Glasbausteine` glass-block windows, East wooden spectator gallery, and twin multi-part olive-green `ABUS 10000 kp` overhead bridge cranes.
- **Geometry:** `102,877` vertices / `126,004` triangles merged into `33` crisp material draw batches (`224 × 180` high-resolution concave concrete bowl surface; `>= 24–32` smooth segments on all transitions & pool coping)
- **Grind Splines:** `110` grindable coping, ledge, rail & closed-loop bowl coping `CapsuleCollider`s (`BMX_GrindMetal.physicMaterial`, verified `max_err = 0.80 cm`)
- **Textures & Decals:** `21` 2K/1K Linear-HDRP PBR material sets (`63` PBR PNGs) + `16` forward-oriented (unmirrored L→R) reference murals, banners & signs + `1` natural cool-daylight indoor HDRI cubemap (`80` PNGs total)
- **Validation:** `MapContentPackValidator` passed with **`Errors=0, Warnings=0`**, `MissingScripts=0`, official `MG_Lit_Basic` / `MG_Lit_Basic_AlphaClip` MashBox SDK shaders enforced.

## 5 Rideable Zones

1. **Zone 1 (`Z = -25.0 .. -14.5`, Entrance):** Full-width `1.75 m` birch entrance quarterpipe, curved 90° West corner pocket, East roll-in bank-to-quarter hip, recessed concrete entrance bays, blue folded cinema seats, `Rauchen verboten!` barrier sign, open doorway & steel gantry stairs.
2. **Zone 2 (`Z = -14.5 .. -1.5`, Street Center):** Long West wall birch quarterpipe past `GROBB SHOP`, freestanding smooth cast-concrete hip-quarter (`1.15 m`), 4-stair set with crimson-red painted risers, hexagonal black coffin manual pad with white cross (`+`) & side kicker, elevated East birch plaza (`0.68 m`) with grey curved silhouette wallride, angled wall-rail, black down-ledge + 3-stair drop & East flat ledge.
3. **Zone 3 (`Z = -1.5 .. +7.5`, Mid-Hall Flow):** Tall `2.28 m` West birch quarter extension, long West flat ledge / manual box, A-frame curb rail, double-sided birch spine-hip transfer with sub-box, center BMX launch box / tabletop & East low flat ledge.
4. **Zone 4 (`Z = +7.5 .. +12.2`, Rear Turnaround):** 3-section rear birch turnaround ramp wall (`1.85 m`) rising smoothly to the bowl deck (West quarter, central roll-in bank with rolled knuckle, East quarter with dark coping, East corner bank).
5. **Zone 5 (`Z = +12.2 .. +25.0`, Concrete Bowl):** Sunken hand-troweled concave concrete multi-pocket pool bowl (`~13.6 m × 10.6 m`, `1.51–1.83 m` deep) with true circular BMX pool transitions (`r_tr = 1.12 × depth`), clean flatbottoms & smooth rounded waterfall drop between the deep West pocket and shallow front-right pocket, seamlessly blended central `3.15 m` concrete tombstone extension, right-side protruding peninsula hip with flush `0.14 m` black-and-white checkered ceramic pool tile band & nose medallion, far-right raised concrete corner hip, continuous 24-segment round steel pool coping, historic 52-block dentil cornice, `BUILD RAMPS NOT BOMBS` mural & bowl-corner sofas.

## Local PC Installation (BMX Streets)

Extract `output/MrWilsonSkatehalle_modio_pc.zip` (or copy `mr wilson skatehalle.bundle`, `mr wilson skatehalle.manifest`, and `mr wilson skatehalle.png`) into:

```text
%USERPROFILE%\Documents\BMX Streets\Maps\MrWilsonSkatehalle\
```

## Regenerating Assets & Rebuilding in Unity

1. **Regenerate PBR textures & graphic decals (Blender 5.3 Python):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" .\generate_textures.py
   ```
2. **Regenerate 3D skatehall OBJ & grind splines (Blender 5.3):**
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-exit-code 1 --python .\generate_park.py
   ```
3. **Build HDRP Scene, Render 6 Verification Views + Cover, Validate & Package in Unity `2022.3.62f2`:**
   Copy `unity-package/Editor/MrWilsonHdrpMapBuilder.cs` into `Assets/Editor/` of `MashBoxMapsProject`, then run:
   ```powershell
   & "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -batchmode -quit -projectPath "C:\Users\roese\Documents\Modding\MashBoxMapsProject" -executeMethod Luuke42.MrWilsonSkatehalle.Editor.MrWilsonHdrpMapBuilder.BuildAndInstallAll
   ```

## License

Licensed under **CC BY 4.0** (attribution to **Luuke42** required — see repository `LICENSE` and `CREDITS.md`).
