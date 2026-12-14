# Skatepark Silberhöhe (Halle/Saale): BMX Streets map

Second map project, after `../bockenem-skatepark/`. Address according to freizeitmonster.de: Anhalter Platz 1, 06132 Halle (Saale).

**Status: second draft.** The order of the obstacles follows the owner's description of the park. The surroundings come from 6 photos and 4 Street View images (July 2022). There is no satellite image yet, so **positions, sizes and heights are estimates**. Corrections go into `layout.json` only, then generate again.

**Assumption, please confirm:** the owner described the park standing on the **east** side and looking **west**. From there, left is south, right is north (school), and the back is west (parking lot). This matches ref09 (rider looking north at the school) and ref10 (rider looking west at the back bank).

![Blueprint](output/silberhoehe_blueprint.png)

## Coordinates

Same rules as Bockenem (see `AGENTS.md` in the repo):

- Meters, **+X = east (sports hall), +Z = north (access road, school across it), −X = west (grass-paver parking lot), −Z = south**.
- The exports are deliberately X-mirrored, because Unity negates X on import.

## What the draft contains

Seen from the east side, looking west (the spawn is there and faces west):

| Owner's description | Obstacles (`layout.json` id) | Estimated size |
|---|---|---|
| left: wide bank with a quarter in the middle | `bank_south_west`, `quarter_south_middle`, `bank_south_east` (south edge) | 1.2 m high, 17 m long |
| middle: small wide spine with double coping | `spine_double_coping` (two copings 0.3 m apart) | 0.8 m high, 7 m long |
| a hubba along it | `hubba_ledge` (concrete, edges grindable) | 0.35 m above the bank-top-bank |
| behind the hubba, left to right: bank-top-bank | `funbox_bank_top_bank` | 0.7 m high, 6 m top |
| behind that: hip with transition | `hip_south_face`, `hip_north_face`, `hip_deck` (tip points west) | 0.7 m high |
| right: angular U-shaped row of quarters, open towards the park | `quarter_u_north`, `quarter_u_west_arm`, `quarter_u_east_arm` with decks | 1.0 m high |
| the quarter going to the back has another quarter behind it | `quarter_behind_west_arm` (back to back with the west arm) | 1.0 m high |
| straight ahead at the back: long wide bank, rounded at the top, sharp at the bottom | `bank_back_west_long` (whole west edge) | 1.0 m high |
| with two protruding banks, sharp at the top, rounded at the bottom | `bank_back_protruding_south`, `bank_back_protruding_north` | 1.0 m high |

The low flat rail at the entrance (`flatrail_entrance`, ref07) is kept, now in the north-east next to the gate. The grind edges (copings, lips, hubba edges, flat rail) are listed under `grind_edges` in `layout.json`. The copings are also modelled as metal pipes.

**Surroundings:**
- low galvanized fence with the entrance on the north side, hedges at the entrance and on the west side
- access road, with the yellow and blue school across it
- grass-paver parking lot in the west, white sports hall in the east
- bike racks, "Halle rollt" sign, Plattenbau high-rise, trees

**Not modelled yet:** the graffiti, the rainbow mural on the sports hall, the exact building facades.

## Files

- `generate_park.py`: generates everything in `output/` from `layout.json`.
  - Ramps are described by a profile (`line`, `flat`, `arc`, `roll`, `arc_down`) over a footprint (`transition` = rectangle, `face` = convex polygon, used for the hip and the U corners).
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

1. A satellite image with a scale bar. This fixes the size of the pad and the positions.
2. Confirmation of the viewing direction (east → west), and corrections using the blueprint ids.
3. Heights of the decks and banks (a photo with a person next to them is enough).
4. The graffiti and the mural on the sports hall.
