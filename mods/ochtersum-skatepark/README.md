# Skatepark Ochtersum (Hildesheim): BMX Streets map

Third park map, after `../bockenem-skatepark/` and `../silberhoehe-skatepark/`. It rebuilds the **old wooden park** in Hildesheim-Ochtersum, not the new concrete park that the current satellite images show. The KREO DIY park next door is in the surroundings as a simplified, rideable concrete area.

**Status: first draft.** The layout follows the owner's plan `references/plan_owner_layout_nw_up.png` (kept locally, not in the repo), which is turned so that north-west is up. The photos `ref01` to `ref11` give the shapes and colours, `ref07` gives the heights next to a 20" bike. The surroundings were traced from a satellite image and oblique aerial views (kept locally, not in the repo). **Sizes and heights are estimates.** Corrections go into `layout.json` only, then generate again.

![Blueprint](output/ochtersum_blueprint.png)

## Coordinates

- Meters, **+Z = up in the plan (north-west), −Z = down (south-east, plateau), +X = right in the plan (north-east), −X = left (south-west, woods)**. "Oben" in the owner's words means +Z.
- Plan pixels to meters: about 11.5 px per meter, origin at plan pixel (265, 360): `x = (px - 265) / 11.5`, `z = (360 - py) / 11.5`. The pad is about 22 × 50 m.
- `map_scale` 1.0. The exports are deliberately X-mirrored, because Unity negates X on import (world = layout coordinates).

## What the draft contains

Reddish brown plywood ramps on a floor of warm grey pavers. Curbs and manny pads are wooden too; the plateau ramps and the boards on the plateau are light grey; stairs, plateau curbs, walls and the side walls of all wooden ramps are white.

| Area | Obstacles (`layout.json` id) | Estimated height |
|---|---|---|
| top left: miniramp, axis left-right, with flat bottom and pipe coping (ref03, ref05, ref07), right deck 2 m wide; on the top 1.5 m (plan up) both sides are 0.5 m higher (2.1 m, steep extension above the coping, ref14); closed wooden walls (no gaps, ref12, ref14) around the left deck and along the back and right side of the right deck | `miniramp_west`, `miniramp_flat_bottom`, `miniramp_east`, `miniramp_west_ext`, `miniramp_east_ext`, `wall_miniramp_*` | 1.6 m, top end 2.1 m, walls 1.0 m above the deck |
| below the right deck of the miniramp: short, steep roll-in down to the floor (3 m long, 38° in the middle), rounded at the top and the bottom (ref14) | `roll_in` | 1.6 m |
| right of the miniramp deck, at the top edge: "Quarter mit Schräge", a quarter facing down whose coping and deck fall towards the right (ref12), wooden wall behind it | `quarter_sloped_top` (type `sloped_transition`), `wall_quarter_sloped_top_back` | 2.1 m → 1.4 m (raised like the top end of the miniramp) |
| left of the miniramp: steep 90° quarter of vertical planks, 1.5 m wide, turned 30°; its top is flush with the top of the wall on the miniramp deck (ref03) | `steep_quarter` | 2.6 m |
| top right: small spine of two concrete quarters back to back, 2 m wide, ridge turned 65° clockwise from plan-up; each quarter rises to 45° and ends in a small 6 cm flat edge with a steel angle, 8 cm gap between them | `mini_spine_a`, `mini_spine_b` | 0.6 m |
| right: two wooden manny pads side by side (brown and white) with a raised divider between them (ref01); a wide charcoal wooden curb with pipe coping along the right edge, half of it on the lawn (ref04) | `manny_pad_west`, `manny_pad_divider`, `manny_pad_east`, `curb_right` | 0.4 m, divider 0.7 m, curb 0.45 m |
| middle: funbox, ridden up and down in the plan; a pink rail runs from its deck down the lower bank, centred | `funbox_pink_rail`, handrails `funbox_rail_top`, `funbox_down_rail` | 0.6 m |
| left: long charcoal wooden curb along the slanted edge with a trapezoid hump (ref02) | `curb_with_hump` | 0.45 m + 0.25 m hump |
| bottom: plateau (ref11, ref13). Standing in front of it and looking down (so the viewer's left is +X), from left to right: London gap (bank, 1.2 m gap, landing), white curb whose top only rises and ends with the angle at the top (no flat part), stairs (5 steps) with a bank on the left part and a pink rail, white curb, bank, flyout quarter (transition up to 45°, 45° bank at the top, round coping). At the back on the plan-left edge (miniramp up) a brown plywood wallride (`wood`): rounded at the bottom, then a slope, a 25 cm platform and a brown wooden wall. No other railings on the plateau. | `london_gap_bank`, `plateau_deck_gap`, `plateau_curb_left/right`, `stair_bank`, `stair_step_1..5`, `plateau_bank`, `plateau_flyout`, `plateau_deck`, `wallride_ramp`, `wallride_wall`, handrail `stair_rail` | 0.9 m, curbs 0.5 → 1.3 m, wallride platform 1.7 m, wall 2.6 m |

Grind edges (`grind_edges` in `layout.json`): pipe `coping` on the miniramp, the quarters, the flyout and the inner edge of the right curb; flat steel `angle` on the funbox, the spine and the bank tops; `ledge` on the curb with hump (both edges), the outer edge of the right curb, the manny pads (outer edges, both ends and divider), the side edges of the funbox deck, the rising top edges of the plateau curbs, the London gap landing and the lip of the wallride platform. The three pink rails are handrails. Every spline was checked against the geometry with vertical ray casts: the spline lies on the edge (±4 cm) and the surface drops next to it; rails are at least 15 cm above the surface below. In Unity every spline becomes a thin `CapsuleCollider` (layer `Grind` if it exists).

**Materials** (`generate_textures.py`, written to `output/textures/`). The colours were measured in the owner's photos (mean RGB of the surfaces):
- `wood`: reddish brown painted plywood sheets (1.22 × 2.44 m) with seams, screw rows and worn spots (miniramp, quarters, funbox, roll-in, left manny pad, plateau wallride ramp & back wall)
- `wood_dark`: the same in charcoal (curbs, manny pad divider)
- `wood_grey`: the same in light grey (plateau ramps, wooden boards on the plateau)
- `wood_white`: the same in white (stairs, plateau curbs, miniramp/quarter walls, right manny pad, and thin side panels that `generate_park.py` puts on both open ends of every wooden ramp)
- `wood_slats`: vertical dark charcoal planks of the steep quarter
- `pavers`: warm grey 20 × 10 cm concrete pavers in stretcher bond, some reddish stones (floor)
- The graffiti on the real ramps is not reproduced, because it is the work of other artists.

**Surroundings** (from the satellite image and the oblique views): pavers over the whole park outline (also the top corners); the footpath runs past the park on its left side, from the north-west to the toilet house and parking pullout (with 2 parked low-poly cars) and on to the south-east; bike racks and the red bin stand on the lawn behind the curb with hump. On the left the wood inside the loop of the B243 ramp, the ramp loop road, and the Landstraße B243 (`±160 m` polyline) complete with gravel shoulders (`Bankett`), solid edge lines, dashed centerlines, galvanized guardrails (`Leitplanken`), black-and-white `Leitpfosten`, cobra-head street lamps, and 2 yellow German road signs. On the right the upgraded 5.5 m ball-stop net and a full FIFA/DFB `68 × 105 m` football pitch (`turf_light`/`turf_dark` mowed stripes, full white markings, center circle/spots/boxes/arcs, 2 full `7.32 × 2.44 × 2.0 m` 3D goals + sideline youth goal with nets, 4 corner flags, west spectator rail, 2 east covered dugouts, and 4 corner `14 m` floodlight masts). Towards the north-west: the KREO DIY park as a simplified rideable concrete area, two red containers, a grey club house, and a green artificial turf court with a ball-stop fence. Three high-rises far away in the north-west. The new concrete park is left out.

## Assumptions to check

- The miniramp is 12.9 m wide in the plan, which is very wide for a miniramp. It is modelled as drawn.
- "Quarter mit Schräge": the height at the right end (1.4 m) is a guess from ref12.
- The roll-in is 2 m wide; for that the right deck of the miniramp is 2 m wide.
- Walls: only on the miniramp decks and behind the sloped quarter. Where exactly they stand is a guess.
- Plateau: the widths of the parts, and how far the wallride reaches, are estimated from ref11 and ref13.
- Some shapes in the plan could not be identified and are left out.

## Files

- `generate_park.py`: generates everything in `output/` from `layout.json`. It reuses the ramp primitives of `../silberhoehe-skatepark/generate_park.py` (profiles `line`, `flat`, `arc`, `roll`, `arc_down` over `transition`, `face` and `deck` footprints). It adds `wall` (closed wall from the ground, `footprint` and `top` heights at both ends) and `sloped_transition`: a transition whose whole profile is scaled from `heights[0]` to `heights[1]` along X, built from `slices` convex strips. Every profile segment becomes one closed convex solid with a checked signed volume > 0.
- `generate_textures.py`: the six textures above (helpers from `../silberhoehe-skatepark/generate_textures.py`).
- `output/ochtersum_skatepark.obj` / `.glb`: the map, X-mirrored.
- `output/grind_splines.json`: spawn, `map_scale`, grind edges.
- `output/preview_*.png`, `output/iso_looking_up.png`, `output/iso_looking_down.png`, `output/iso_from_right.png`, `output/ochtersum_blueprint.png`: check images. `Skatepark Ochtersum.png` is the map thumbnail.
- `unity-package/Editor/OchtersumMapBuilder.cs`: full Unity `2022.3.62f2` MashBox SDK HDRP builder (`MG_Lit_Basic` / `MG_Lit_Basic_AlphaClip`, auto-sync from `output/`, shared Bockenem PBR textures, grounded `[MashBox] Spawn Location.prefab`, `BMX_GrindMetal.physicMaterial`, `Lightmapping.Bake()`, `MapContentPackValidator`, HDRP verification renders, `MGBundleBuildPreparation`, `ChunkBasedCompression` install to `Documents\BMX Streets\Maps\OchtersumSkatepark\skatepark ochtersum.{bundle,manifest,png}`).

## Build on the Unity PC

1. `python generate_park.py` (only if `layout.json` or the generator changed).
2. Copy into the HDRP project:
   - `unity-package/Editor/` → `Assets/OchtersumSkatepark/Editor/`
   - `output/` → `Assets/OchtersumSkatepark/output/`
   - **Textures:** additionally `../bockenem-skatepark/output/textures/` → `Assets/OchtersumSkatepark/output/textures/`. These are the shared PBR textures (asphalt, concrete, steel, grass, …) and the skybox; they are not duplicated in the repo. If a shared texture is missing there, the builder takes it from `Assets/BockenemSkatepark/output/textures/` (warning in the console) and only reports an error when it is missing in both places.
3. **Tools → BMX Streets → Ochtersum → Build All (Setup + Bake + Export)**, or from the command line:

   ```
   -executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll
   ```
4. Copy `Exports/OchtersumSkatepark/Skatepark Ochtersum` (no extension) and `Skatepark Ochtersum.png` to `Documents\BMX Streets\Maps\`.

The builder has not been compiled in Unity yet. If there are compile errors, compare it with `SilberhoeheMapBuilder.cs`.
