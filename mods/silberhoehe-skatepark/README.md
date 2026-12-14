# Skatepark Silberhöhe (Halle/Saale): BMX Streets map

Second map project, after `../bockenem-skatepark/`. Address according to freizeitmonster.de: Anhalter Platz 1, 06132 Halle (Saale).

**Status: first draft.** It was built from 4 photos and 4 Street View images (July 2022), without a satellite image. The obstacle types and the surroundings come from the images. **Positions and heights are estimates** (no scale). Corrections go into `layout.json` only, then generate again.

![Blueprint](output/silberhoehe_blueprint.png)

## Coordinates

Same rules as Bockenem (see `AGENTS.md` in the repo):

- Meters, **+X = east (sports hall), +Z = north (access road, school across it), −X = west (grass-paver parking lot), −Z = south**.
- The exports are deliberately X-mirrored, because Unity negates X on import.

## What the draft contains

| Obstacle (`layout.json` id) | Where | Source |
|---|---|---|
| `deck_north` + `bank_north_long` + `bank_east_ste` + `deck_east` | north-east corner: plateau by the fence, long bank and "STE" bank, inside corner between them | ref03 |
| `kicker_ama` | north edge, left of the long bank | ref02, ref03 |
| `deck_northwest` + `bank_northwest_bombshell` (curved quarter) | north-west, people sit on the deck | ref02, ref07 |
| `flatrail_entrance` (0.30 m) | in the entrance path from the north | ref07 |
| `bank_west_long` | west edge | ref01 |
| `funbox_center` (box with ramps on both sides, side faces = ledges) | middle west | ref02 |
| `pyramid_center` | middle | ref01, ref04 |
| `deck_south` with railing + `bank_south_long` | south edge | ref01, ref03 |
| `kicker_cotor` | south-east | ref01 |

**Surroundings:**
- low galvanized fence with the entrance on the north side, hedges at the entrance and on the west side
- access road, with the yellow and blue school across it
- grass-paver parking lot in the west, white sports hall in the east
- bike racks, "Halle rollt" sign, Plattenbau high-rise, trees

**Not modelled yet:** the graffiti, the rainbow mural on the sports hall, the exact building facades.

## Files

- `generate_park.py`: generates everything in `output/` from `layout.json`.
  - Every obstacle is a closed convex solid (convex hull), and the script checks that each has a signed volume > 0.
  - The curved quarter is built from 10 convex strips on a circular arc.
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
2. Corrections to the order: which obstacle is where (the blueprint ids can be used).
3. Heights of the decks and banks (a photo with a person next to them is enough).
