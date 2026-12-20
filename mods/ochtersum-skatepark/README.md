# Skatepark Ochtersum (Hildesheim): BMX Streets AAA HDRP Map

Photo-matched AAA / film-reference Unity `2022.3.62f2` HDRP rebuild of the **old wooden skatepark** in Hildesheim-Ochtersum, Germany (matched 1:1 to real reference photos `user_ref01..user_ref04`). The KREO DIY park next door is included in the surroundings as a simplified, rideable concrete area.

![Hero Cover](output/OchtersumSkatepark_cover_1920x1080.png)

## Coordinates & Scale

- Meters, **+Z = north-west (miniramp end), −Z = south-east (plateau end), +X = north-east (football pitch), −X = south-west (seamless green lawn, footpath, woods)**.
- `map_scale: 1.2` applied uniformly to geometry, grind splines, spawn point, and world-space UVs (while protecting feature-mapped UVs on magenta square-tube rails, steel entry toe-plates, and high-rise facades). Exports are X-mirrored so Unity world coordinates match layout coordinates 1:1.

## Obstacles & Grind Splines (59 segments / 50 Unity splines)

| Area | Obstacles (`layout.json` id) | Height / Notes |
|---|---|---|
| North-west miniramp | `miniramp_west`, `miniramp_flat_bottom`, `miniramp_east`, `miniramp_west_ext`, `miniramp_east_ext`, `wall_miniramp_*` | 1.6 m (2.1 m extensions), 24-seg galvanized pipe coping, weathered matte white concrete backing walls (`#DCDAD5`) |
| Roll-in | `roll_in` | 1.6 m chestnut phenolic roll-in from east miniramp deck with clean steel entry toe-plate |
| Sloped-top quarter | `quarter_sloped_top`, `wall_quarter_sloped_top_back` | 2.1 m → 1.4 m dark phenolic transition with continuous arc-length UVs, 24-seg coping & sloped weathered white backing wall (`user_ref01`) |
| Steep plank quarter | `steep_quarter` | 2.6 m steep 90° vertical charcoal timber slats |
| Concrete mini-spine | `mini_spine_a`, `mini_spine_b` | 0.6 m concrete spine with 24-seg galvanized ridge coping |
| East manny pads & curb | `manny_pad_west`, `manny_pad_divider`, `manny_pad_east`, `curb_right` | 0.4 m pads (0.7 m divider) with weathered white concrete rims & galvanized L-angle coping; 0.45 m dark curb w/ pipe coping |
| Center funbox & kinked rail | `funbox_pink_rail`, `funbox_rail_top`, `funbox_down_rail` | 0.6 m chestnut phenolic funbox (`1.22 m` panels), clean bolted blue-grey steel entry toe-plates (`#3E454D`), white cheeks, continuous mitered deep magenta-pink (`#A6245A`) chamfered square-tube kinked rail w/ bolted base plates & metallic silver top grind wear (`user_ref03`, `user_ref04`) |
| West hump curb | `curb_with_hump` | 0.45 m → 0.70 m charcoal curb along the slanted west edge |
| South plateau, 5-stair, hubbas & wallride | `london_gap_bank`, `plateau_lower_platform`, `plateau_deck_gap`, `plateau_curb_left/right`, `stair_bank`, `stair_step_1..5`, `stair_rail`, `plateau_bank`, `plateau_flyout`, `plateau_deck`, `wallride_ramp`, `wallride_wall` | 0.9 m plateau, weathered matte white concrete 5-stair & flanking sloped white hubbas with 3D beveled galvanized steel L-angle coping, deep magenta-pink square-tube down-rail, phenolic banks/flyout, and dark phenolic quarter/wallride backed by a weathered matte white concrete wall (`user_ref01`, `user_ref02`, `user_ref03`) |

- **59 verified grind edge segments -> 50 Unity grind splines** (`3` continuous multi-knot splines on `funbox_rail` flat→down kink and `curb_with_hump` sides A/B + `47` standalone 2-knot splines; by segment type: `3` rails, `10` coping pipes, `8` hubba steel L-angles/lips, `38` curb/manny-pad/divider/plateau/funbox/KREO ledges) exported to `output/grind_splines.json` and wired to `Ochtersum_GrindEdges` (`Default` layer `0`, `SplineContainer` + `MashBoxSDK.Maps.Spline.MBSplineComponent`).
- **Official BMX Streets 2.0 smooth low-friction (`0.02`) collider architecture**:
  - Rail bar geometry (`rail_bar_*`) is separated from support posts/baseplates (`rail_post_*`); bars have zero jagged beveled `MeshCollider`s and instead use `3` dedicated smooth `BoxCollider`s (`64 × 46 mm × 1.2`, centered flush beneath the visual rail top) with `BMX_GrindMetal.physicMaterial` (`0.02` friction, `Minimum` combine).
  - All `56` curb, ledge, hubba, manny-pad, plateau drop-off, funbox, KREO box, and coping edges use recessed flush `CapsuleCollider`s (`radius = 0.020 m` for ledges/curbs/angles, `0.024 m` for copings — zero bulge above flat manual tops) plus `66` low-friction `BMX_GrindMetal` (`0.02`) `MeshCollider`s directly on all curb/ledge/hubba/manny-pad/plateau/coping/KREO box meshes.

## 2K Photo-Matched PBR Materials (`generate_textures.py`)

Self-contained 2048 px PBR generator (Albedo + Normal + HDRP MaskMap, MashBox SDK `MG_Lit_Basic` / `MG_Lit_Basic_AlphaClip`):
- `wood`: chestnut-brown phenolic SkateLite (`Siebdruckplatte`, `~#5A3B2E`–`#463128`), `1.22 × 2.44 m` sheets, fasteners & longitudinal tire dust
- `wood_dark` / `wood_grey` / `wood_slats`: charcoal phenolic, warm-grey plateau panels, dark vertical planks
- `wood_white`: weathered matte white-painted concrete (`#DCDAD5`) with subtle vertical rain streaks, precast panel joints & shoe/tire scuffs (no shiny plastic, no repeating graffiti)
- `toeplate_steel`: clean bolted blue-grey steel ramp entry toe-plates (`#3E454D`) with scuffed front lip & fastener bolts (visual-only non-snagging trim)
- `magenta_rail`: deep magenta-pink (`#A6245A`) powder-coated square-tube steel rail with per-pixel brushed raw-steel silver grind wear along the top surface
- `pavers`: 4 × 4 m tile of 800 unique `20 × 10 cm` running-bond concrete pavers (`Beton-Rechteckpflaster`, tiling `0.50` -> zero repetition)
- `concrete_weathered` / `galvanized_steel` / `wire_mesh_fence` (alpha-cutout diamond wire mesh) / `grass_summer` / `ochtersum_highrise` / `ochtersum_summer_skybox` (2048 × 1024 crisp blue German summer sky with cumulus clouds)

## Surroundings & AAA Summer Foliage

- Seamless green summer lawn west perimeter (west red-brick retaining wall removed) with precast concrete pad border curbs (`Tiefbordsteine`)
- See-through alpha-cutout galvanized wire-mesh fence behind the south meadow (`user_ref02`, `user_ref03`) & upgraded 5 m east ball-stop fence
- Multi-part film-reference galvanized floodlight masts (3 slim park perimeter masts + 4 twin-head football pitch corner masts)
- **304 instanced AAA Blender 5.3 summer deciduous trees** (`oak_broadleaf_a/b`, `birch_a`, `poplar_a/b` from `mods/shared-foliage/`) + **49 Blender 5.3 broadleaf shrubs** (`ochtersum_shrub_a/b.fbx` via `generate_summer_shrubs_blender.py`) — zero primitive sphere/cone trees
- Full `68 × 105 m` German football pitch, Landstraße B243 & ramp loop, parking pullout with detailed cars, upgraded 1970s Hildesheim residential high-rises, green turf court, and rideable KREO DIY park

## Build & Packaging Pipeline

1. Generate Blender 5.3 summer shrubs (if needed):
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" -b --factory-startup -P generate_summer_shrubs_blender.py
   ```
2. Generate 2K PBR textures + skybox + 3D park mesh + grind splines + foliage placements:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" generate_park.py
   ```
3. Build, bake, validate (`Errors=0, Warnings=0`), render all HDRP views, and install to `Documents\BMX Streets\Maps\OchtersumSkatepark\`:
   ```powershell
   Start-Process -FilePath "C:\Program Files\Unity 2022.3.62f2\Editor\Unity.exe" -ArgumentList @("-batchmode","-quit","-projectPath","`"C:\Users\roese\Documents\Modding\MashBoxMapsProject`"","-executeMethod","Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll") -Wait -PassThru
   ```
4. Package clean mod.io PC ZIP (`output/OchtersumSkatepark_modio_pc.zip`):
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\5.3\python\bin\python.exe" package_modio_zip.py
   ```
