# Skatepark Silberhöhe (Halle/Saale): BMX Streets map (in progress)

Second map project, after `../bockenem-skatepark/`. Address according to freizeitmonster.de: Anhalter Platz 1, 06132 Halle (Saale). No dimensions or plan of the park are published online.

**Status:** reference photos have been collected. Geometry follows once a satellite image with a scale bar is available. The photos do not show reliably how the obstacles relate to each other, and Bockenem needed exactly this information.

## Reference photos (`references/`)

| File | Content |
|---|---|
| `ref01_bw_from_deck_railing.jpg` | Older black-and-white wide-angle shot, taken from the raised paved deck behind the railing. |
| `ref02_green_overview_school.jpg` | Current state with green painted obstacles. The blue and yellow school building is in the background. |
| `ref03_green_bank_row.jpg` | Row of connected banks along the back edge, with the fence and the "Halle rollt" sign. |
| `ref04_green_from_lawn.jpg` | View from the lawn. High-rise on the left, white building and rainbow wall behind. |

## Obstacles seen in the photos (not yet placed)

- **Surface:** asphalt/concrete flat in large slabs. Banks and the deck are made of grey paving stones (brick paving). The run-ups are painted green with graffiti.
- **Raised deck:** a paved platform with a steel railing along its edge. A paved bank with a large graffiti face runs down from it into the flat (ref01, foreground). The kicker or wedge with the "Cotor" graffiti sits at the deck edge.
- **Long bank along one side:** paved, with graffiti, partly in two levels (ref01 left; ref03 foreground: long green bank with red graffiti).
- **Row of banks along the back edge:** two or three connected kickers or banks, painted green (ref02 right, ref03).
- **Funbox / pyramid** in the middle: a small hip with a wedge, plus a box with a ramp ("Wotte" graffiti, ref02).
- **Quarter or bank with box** at the back left ("Bombshell" graffiti, ref02).
- **Fence segment / barrier** standing loose on the plaza (ref01).
- **Surroundings:**
  - metal bar-mesh fence with a gate
  - lawn with a path and trees
  - blue and yellow school building
  - Plattenbau high-rise
  - "Halle rollt" sign at the fence

## Needed for the build

1. A satellite image with a scale bar (Google Maps or similar), as for Bockenem.
2. The order of the obstacles, if it is not clear from the satellite image.
3. Optional: heights of the deck and the banks, or a photo with a person next to them for scale.

The technology (HDRP builder, mirrored exports, closed ramp bodies, grind colliders) is reused from the Bockenem map. See the coordinate rules in the repo's `AGENTS.md`.
