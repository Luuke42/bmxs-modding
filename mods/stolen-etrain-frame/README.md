# Stolen E-Train style frame (BMX Streets)

Parametric 3D BMX street frame modelled on the owner's **Stolen Bikes E-Train**, with its two distinctive details:

- **Reversed integrated seat clamp:** slot, clamp ears and bolt face **forward** (towards the head tube), not backwards.
- **"S" cut-out at the front:** cut through both side walls of the head tube, with two small vent holes above it (see `references/ref02_etrain_owner_photo.jpg`). There is no gusset plate. In the mesh, the S is a dark inlay (`frame_s_cutout_dark`) that follows the tube surface.
- **Colour:** mint/"Tiffany" gloss, sampled from the catalog photo (sRGB approx. 141, 216, 193).

![Side view](output/frame_side_preview.png)

## Files

- [`generate_frame.py`](generate_frame.py) creates everything in `output/`:
  - `stolen_etrain_frame.obj` / `.glb`. Mesh groups: `frame_*` = paint, `frame_s_cutout_dark` = black (S and vent holes), `clamp_bolt_steel` = bolt.
  - `frame_albedo.png`, `frame_normal.png`, `frame_hdrp_maskmap.png`. Paint material, 1024 px, HDRP MaskMap: sRGB off.
  - `frame_side_preview.png`. Orthographic side view from the drive side (-X) with a 20 × 2.4" wheel for scale.
- [`references/`](references/): catalog side view (`ref01`) and the owner's frame (`ref02`).

## Coordinates and geometry

- Units are meters. The origin is the **bottom bracket center**, `+Y` points up, `+Z` points forward (head tube), `X` is lateral. The frame is symmetric in X.
- All dimensions are at the top of `generate_frame.py` in `GEOMETRY`, with typical street-frame values for now:
  - top tube 20.75"
  - head angle 75.5°, seat angle 71°
  - chainstay 13.0"
  - BB height approx. 11.6"
  - integrated headset, Mid BB, 14 mm dropouts with 110 mm spacing
- **Matched to photos:** colour, and the position of the S and the vent holes. **Still approximate:** the S is a bold sans-serif glyph, while the real one is more of a script S. The white "etrain" script on the top tube and the small top-tube/head-tube gusset are not modelled yet. Tube geometry uses typical values.

## In BMX Streets

How BMX Streets loads custom frames is still unknown, as with the other bike-part mods (tyres, seat). On the Unity PC:
- find out how existing frame mods from mod.io are built (bundle, naming, pivot), see the open points in the repo's `AGENTS.md`,
- then match pivot and scale.

The BB-centered origin and meter units should fit most bike rigs.
