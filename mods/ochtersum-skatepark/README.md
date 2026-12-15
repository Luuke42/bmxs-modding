# Skatepark Ochtersum (Hildesheim): BMX Streets map

Third park map, after `../bockenem-skatepark/` and `../silberhoehe-skatepark/`. It rebuilds the **old wooden park** in Hildesheim-Ochtersum, not the new concrete park that the current satellite images show. The KREO DIY park next door is not part of the map.

**Status: first draft.** The layout follows the owner's plan `references/plan_owner_layout_nw_up.png` (kept locally, not in the repo), which is turned so that north-west is up. The photos `ref01` to `ref11` give the shapes and colours, `ref07` gives the heights next to a 20" bike. The surroundings were traced from a satellite image and oblique aerial views (kept locally, not in the repo). **Sizes and heights are estimates.** Corrections go into `layout.json` only, then generate again.

![Blueprint](output/ochtersum_blueprint.png)

## Coordinates

- Meters, **+Z = up in the plan (north-west), −Z = down (south-east, plateau), +X = right in the plan (north-east), −X = left (south-west, woods)**. "Oben" in the owner's words means +Z.
- Plan pixels to meters: about 11.5 px per meter, origin at plan pixel (265, 360): `x = (px - 265) / 11.5`, `z = (360 - py) / 11.5`. The pad is about 22 × 50 m.
- `map_scale` 1.0. The exports are deliberately X-mirrored, because Unity negates X on import (world = layout coordinates).

## What the draft contains

Dark brown plywood ramps on a floor of reddish-grey pavers, concrete curbs, manny pads and plateau.

| Area | Obstacles (`layout.json` id) | Estimated height |
|---|---|---|
| top left: miniramp, axis left-right, with flat bottom and pipe coping (ref03, ref05, ref07), right deck 2 m wide | `miniramp_west`, `miniramp_flat_bottom`, `miniramp_east` | 1.6 m |
| below the right deck of the miniramp: roll-in down to the floor | `roll_in` | 1.6 m |
| right of the miniramp deck, at the top edge: quarter facing down, with a bank ("Schräge") beside it up to the same deck | `quarter_with_bank`, `quarter_with_bank_bank` | 1.6 m |
| left of the miniramp: steep 90° quarter of vertical planks, turned 30° (ref03) | `steep_quarter` | 1.95 m |
| top right: mini spine, turned 20° | `mini_spine` | 0.6 m |
| right: two manny pads side by side (split left/right) with a raised divider between them (ref01); a wide curb along the right edge, half of it on the lawn (ref04, ref08) | `manny_pad_west`, `manny_pad_divider`, `manny_pad_east`, `curb_right` | 0.3 m, divider 0.5 m, curb 0.45 m |
| middle: funbox, ridden up and down in the plan; a pink rail runs from its deck down the lower bank, centred | `funbox_pink_rail`, handrails `funbox_rail_top`, `funbox_down_rail` | 0.6 m |
| left: long diagonal curb along the slanted edge with a hump (ref02) | `curb_with_hump` | 0.45 m + 0.3 m hump |
| bottom: plateau with stairs (5 steps), a bank beside the stairs, a pink stair rail, two hubbas, two London gaps (bank, gap, deck) and a wallride at the back left (ref06, ref10, ref11) | `london_gap_bank_left/right`, `plateau_deck_*`, `stair_bank`, `stair_step_1..5`, `stair_hubba_left/right`, `wallride`, handrail `stair_rail`, `railing_plateau_*` | 0.9 m, wallride 2.4 m |

Grind edges (`grind_edges` in `layout.json`): pipe `coping` on the miniramp, the quarters and the spine; flat steel `angle` on the funbox and bank tops; `ledge` on the curbs, manny pads (outer edges and divider), hubbas and the London gap lips. The two pink rails are separate handrails.

**Materials** (`generate_textures.py`, written to `output/textures/`):
- `wood`: dark brown painted plywood sheets (1.22 × 2.44 m) with seams, screw rows and worn spots
- `wood_slats`: vertical dark planks of the steep quarter
- `pavers`: reddish-grey 20 × 10 cm concrete pavers in stretcher bond (floor)
- The graffiti on the real ramps is not reproduced, because it is the work of other artists.

**Surroundings** (from the satellite image and the oblique views): lawn, woods with about 70 trees on the left, tree rows, the ball net and the football pitch with a goal on the right, the road and footpaths at the bottom left, a small toilet house, bike racks, a red bin and three high-rises far away in the north-west. The KREO DIY park and the new concrete park are left out.

## Assumptions to check

- The miniramp is 12.9 m wide in the plan, which is very wide for a miniramp. It is modelled as drawn.
- "Quarter mit Schräge": modelled as a quarter and a bank side by side, both facing down. The bank is a guess.
- The divider between the manny pads (0.5 m) and the pad heights (0.3 m) are guesses from ref01.
- The roll-in is 2 m wide; for that the right deck of the miniramp is 2 m wide.
- The right part of the plateau: ref06 shows a quarter up to a higher deck. The draft has a London gap there instead.
- Some shapes in the plan could not be identified and are left out.

## Files

- `generate_park.py`: generates everything in `output/` from `layout.json`. It reuses the ramp primitives of `../silberhoehe-skatepark/generate_park.py` (profiles `line`, `flat`, `arc`, `roll`, `arc_down` over `transition`, `face` and `deck` footprints). Every profile segment becomes one closed convex solid with a checked signed volume > 0.
- `generate_textures.py`: the three textures above (helpers from `../silberhoehe-skatepark/generate_textures.py`).
- `output/ochtersum_skatepark.obj` / `.glb`: the map, X-mirrored.
- `output/grind_splines.json`: spawn, `map_scale`, grind edges.
- `output/preview_*.png`, `output/iso_looking_up.png`, `output/iso_looking_down.png`, `output/ochtersum_blueprint.png`: check images. `Skatepark Ochtersum.png` is the map thumbnail.
- `unity-package/Editor/OchtersumMapBuilder.cs`: derived from the Silberhöhe builder (HDRP light, bake, export, grind colliders), with plywood, slat, paver and pink rail materials. Menu: **Tools → BMX Streets → Ochtersum → …**

## Build on the Unity PC

1. `python generate_park.py` (only if `layout.json` or the generator changed).
2. Copy into the HDRP project:
   - `unity-package/Editor/` → `Assets/OchtersumSkatepark/Editor/`
   - `output/` → `Assets/OchtersumSkatepark/output/`
   - **Textures:** additionally `../bockenem-skatepark/output/textures/` → `Assets/OchtersumSkatepark/output/textures/`. These are the shared PBR textures (asphalt, concrete, steel, grass, …) and the skybox; they are not duplicated in the repo.
3. **Tools → BMX Streets → Ochtersum → Build All (Setup + Bake + Export)**, or from the command line:

   ```
   -executeMethod Luuke42.OchtersumSkatepark.Editor.OchtersumMapBuilder.BuildAll
   ```
4. Copy `Exports/OchtersumSkatepark/Skatepark Ochtersum` (no extension) and `Skatepark Ochtersum.png` to `Documents\BMX Streets\Maps\`.

The builder has not been compiled in Unity yet. If there are compile errors, compare it with `SilberhoeheMapBuilder.cs`.
