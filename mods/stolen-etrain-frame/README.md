# Stolen E-Train style frame (BMX Streets)

Parametric 3D BMX street frame modelled on the owner's **Stolen Bikes E-Train**, with its two distinctive details:

- **Reversed integrated seat clamp:** slot, clamp ears and bolt face **forward** (towards the head tube), not backwards.
- **"S" cut-out at the front:** cut through the front face of the head tube, readable when looking at the bike head-on, with two small vent holes above it (see `references/ref02_etrain_owner_photo.jpg`). There is no gusset plate. In the mesh, the S is a dark inlay (`frame_s_cutout_dark`) that follows the tube surface.
- **Colour:** mint/"Tiffany" gloss, sampled from the catalog photo (sRGB approx. 141, 216, 193).

![Side view](output/frame_side_preview.png)

## Files

- [`generate_frame.py`](generate_frame.py) creates everything in `output/`:
  - `stolen_etrain_frame.obj` / `.glb`. Mesh groups: `frame_*` = paint, `frame_s_cutout_dark` = black (S and vent holes), `clamp_bolt_steel` = bolt.
  - `frame_albedo.png`, `frame_normal.png`, `frame_hdrp_maskmap.png`. Paint material, 1024 px, HDRP MaskMap: sRGB off.
  - `frame_side_preview.png`. Orthographic side view from the drive side (-X) with a 20 × 2.4" wheel for scale.
  - `frame_front_preview.png`. Head-on view of the head tube with the S.
- [`references/`](references/): catalog side view (`ref01`) and the owner's frame (`ref02`).

## Two versions

| | Version 1 (`stolen_etrain_frame.glb`) | Version 2 (`stolen_etrain_frame_v2.glb`) |
|---|---|---|
| Top tube (effective) | 20.75" | 21.0" (21.3" possible, see `VARIANTS`) |
| Chainstay | 13.75" | 13.4" slammed, slot to 13.9" |
| Head angle | 74.5° | 74.75° |
| Seat angle | 71° | 71° |
| BB height | 11.75" | 11.5" |
| Frame height (seat tube) | 8.5" | 9.0" |
| Tubes | TT/DT flare towards the head tube | straight tubes measured from the Stolen Sureshot: TT 31.8, DT 35, ST 28.6, CS 25.4, SS 20 mm |

Both versions have the investment-cast integrated seat clamp: a one-piece collar that blends into the seat tube, with cast webs to the forward-facing ears. The top tube joins just below it. Previews: `frame_side_preview[_v2].png`, `frame_front_preview[_v2].png`.

Fixed on 2026-12-14: the effective top tube used to be measured from the top of the seat tube instead of at head tube height, so the front was about 12 mm (0.47") too long.

## Coordinates and geometry

- Units are meters. The origin is the **bottom bracket center**, `+Y` points up, `+Z` points forward (head tube), `X` is lateral. The frame is symmetric in X.
- All dimensions are at the top of `generate_frame.py` in `GEOMETRY`.
- **Published E-Train specs** (shop listings, see `references/README.md`):
  - top tube **20.75"** (the owner's size; the frame was also sold as 20.5", switch with `TOP_TUBE_SIZE_IN`)
  - chainstay **13.75"**, head angle **74.5°**
  - Spanish BB, integrated headset, integrated seat clamp, non-removable U-brake mounts, 2270 g
- **Owner's spec sheet** (the last four values estimated):
  - head angle 74.5°, seat angle 71°
  - BB height **11.75"** (BB 37 mm above the axle with a 20 × 2.4" wheel)
  - frame height / standover **8.5"** (seat tube, BB center to top)
  - also: 14 mm dropouts with 110 mm spacing
- **From the photos (shape only):**
  - mint colour
  - top tube flaring towards the head tube, flared down tube junction, wider lower head tube
  - small gusset on top of the top tube/head tube junction
  - three cable guides under the top tube
  - U-brake posts on the seatstays
  - S cut through the front of the head tube with two vent holes above it
- The catalog photos are perspective shots: rear end smaller, frame tilted by about 13°. Measuring them gives errors of several degrees, so the photos were **not** used for lengths and angles.
- **Still approximate or missing:**
  - The S uses a curved script font (Script MT Bold from Windows, with fallbacks). It is close to the photo, but not the exact Stolen shape.
  - The white "etrain" script on the top tube is missing.
  - The exact tube diameters are not published.

## In BMX Streets

How BMX Streets loads custom frames is still unknown, as with the other bike-part mods (tyres, seat). On the Unity PC:
- find out how existing frame mods from mod.io are built (bundle, naming, pivot), see the open points in the repo's `AGENTS.md`,
- then match pivot and scale.

The BB-centered origin and meter units should fit most bike rigs.
