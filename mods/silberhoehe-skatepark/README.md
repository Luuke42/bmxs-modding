# Skatepark Silberhöhe (Halle/Saale): BMX Streets map

Second map project, after `../bockenem-skatepark/`. Address according to freizeitmonster.de: Anhalter Platz 1, 06132 Halle (Saale).

**Status: third draft.** The layout follows the owner's plan `references/plan_owner_v2.png` (kept locally, not in the repo), which is not to scale but gives the orientation of every ramp. The photos ref11 to ref14 show the heights next to a 20" bike. The surroundings (buildings, trees, roads, parking lot) were traced from a satellite image and two oblique aerial views (kept locally, not in the repo). Those images still show the old park, so the pad itself still follows the plan, and **its sizes and heights are estimates**. Corrections go into `layout.json` only, then generate again.

![Blueprint](output/silberhoehe_blueprint.png)

## Coordinates

Same rules as Bockenem (see `AGENTS.md` in the repo):

- Meters, **+X = east, +Z = north (pool), −X = west (long bank), −Z = south (high quarter)**. Up in the owner's plan is north.
- Plan pixels to meters: pad 26 × 34 m, `x = -13 + px * 26/920`, `z = 17 - py * 34/1295`.
- The exports are deliberately X-mirrored, because Unity negates X on import.

## What the draft contains

Plan colours: light blue = raised decks (heights differ), orange = transitions (all the same except the high south quarter), dark blue = banks going down from the decks, purple = hubba.

| Area | Obstacles (`layout.json` id) | Estimated height |
|---|---|---|
| west: long bank over the whole side, rounded at the top, sharp at the bottom, with a deck strip | `bank_west_long` | 1.0 m |
| two decks sticking out of it, each with a bank going down to the east (sharp top, rounded bottom) | `protruding_bank_north`, `protruding_bank_south` | 1.0 m |
| north-east: three-quarter pool, open to the south, rounded corners (ref12), railing on the back deck | `pool_back_wall`, `pool_west_wall`, `pool_east_wall`, `pool_corner_west`, `pool_corner_east`, decks `deck_pool_*` | 1.0 m |
| behind the west pool deck: a transition facing west | `quarter_behind_pool_west` | 1.0 m |
| south of the east pool wall: bank going down from the east deck | `bank_below_east_wall` | 1.0 m |
| middle: bank-top-bank (north-south) | `bank_top_bank` with `transition_west_of_box` | 0.7 m |
| hubba between the box and the spine, longer than the box: goes up, flat, down (no flat parts at the ends); the top is as high as the spine | `hubba` (concrete) | 0.3 m at the ends, 1.0 m on top |
| spine with double coping, ridge east-west | `spine_double_coping` | 1.0 m |
| south: high quarter between two banks, decks behind | `quarter_south_high`, `bank_south_west`, `bank_south_east` | quarter 1.4 m, banks 0.9 m |
| south-west corner: lawn, flat rail along its edge (ref13) | `flatrail_lawn` | 0.3 m |

**Please check:** the owner said all transitions are the same height. The box deck is lower here (0.7 m instead of 1.0 m). The top of the hubba is as high as the spine next to it (1.0 m, owner), so it stands 0.3 m above the box deck.

The grind edges (copings, pool corners, lips, hubba edge, flat rail) are listed under `grind_edges` in `layout.json`. The copings are also modelled as metal pipes.

**Surroundings:**
- low galvanized fence with a gate in the north-west, hedge on the west side, lawn in the south-west corner
- traced from the satellite image (`scenery` in `layout.json`, 4.2 px per meter, park centre at pixel 333/430):
  - north: schoolyard and the school with two tall yellow wings and a lower middle part, paved square to the west of it, Plattenbau slabs behind
  - west: Staßfurter Straße, the parking lot (empty, no cars, white stall lines) and a small shed by the fence
  - east: footpath north-south, the white hall "Arche Noah" and a second hall further east, sports ground in the south-east
  - south-west: Kinderschutzbund building; south: Silbertalerstraße with tree rows, ASB senior centre and further Plattenbau blocks (from the oblique views)
  - about 150 trees in the wooded areas, never on roads, paths or buildings
- bike racks and the "Halle rollt" sign

**Not modelled yet:** the graffiti, the rainbow mural on the sports hall, the exact building facades.

## Files

- `generate_park.py`: generates everything in `output/` from `layout.json`.
  - Ramps are described by a profile (`line`, `flat`, `arc`, `roll`, `arc_down`) over a footprint (`transition` = rectangle, `face` = convex polygon, `corner` = rounded pool corner around a centre point).
  - Every profile segment becomes one closed convex solid, and the script checks that each has a signed volume > 0.
- `output/silberhoehe_skatepark.obj` / `.glb`: the map, X-mirrored.
- `output/grind_splines.json`: spawn, `map_scale`, grind edges (coping, ledges, flat rail).
- `output/preview_*.png`, `output/silberhoehe_blueprint.png`: check images. `Skatepark Silberhoehe.png` is the map thumbnail.
- `unity-package/Editor/SilberhoeheMapBuilder.cs`: derived 1:1 from the Bockenem builder (HDRP light, bake, export, grind colliders). It adds a green paint material, school colours and brick for the decks and the parking lot. Menu: **Tools → BMX Streets → Silberhoehe → …**

## Build on the Unity PC

1. `python generate_park.py` (only if `layout.json` or the generator changed).
2. Copy into the HDRP project:
   - `unity-package/Editor/` → `Assets/SilberhoeheSkatepark/Editor/`
   - `output/` → `Assets/SilberhoeheSkatepark/output/`
   - **Textures:** `../bockenem-skatepark/output/textures/` → `Assets/SilberhoeheSkatepark/output/textures/`. These are the shared PBR textures and the skybox; they are not duplicated in the repo.
3. **Tools → BMX Streets → Silberhoehe → Build All (Setup + Bake + Export)**, or from the command line:

   ```
   -executeMethod Luuke42.SilberhoeheSkatepark.Editor.SilberhoeheMapBuilder.BuildAll
   ```
4. Copy `Exports/SilberhoeheSkatepark/Skatepark Silberhoehe` (no extension) and `Skatepark Silberhoehe.png` to `Documents\BMX Streets\Maps\`.

The builder has not been compiled in Unity yet. If there are compile errors, compare it with `BockenemMapBuilder.cs`.

## Needed for an accurate version

1. A current satellite image or measurements of the new park. The available image still shows the old park, so the size of the pad is not fixed yet.
2. Corrections using the blueprint ids, and the real sizes of the pool and the spine.
3. Heights of the decks and banks (a photo with a person next to them is enough).
4. The graffiti and the mural on the sports hall.
