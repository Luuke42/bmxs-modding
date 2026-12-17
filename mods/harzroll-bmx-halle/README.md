# Harzroll BMX Halle (Halberstadt) -- BMX Streets Custom Map

1:1 open-source indoor BMX & skate hall recreation of **Harzroll BMX Halle** (Gleimstrasse 8, 38820 Halberstadt, Saxony-Anhalt, Germany) for **BMX Streets** (Unity `2022.3.5f1` HDRP).

## Highlights

- **Fully enclosed indoor industrial hall** (`30.0 x 14.5 m` layout -> exported at `map_scale = 1.15` = `34.5 x 16.7 m`, suspended ceiling at `6.5 m` scaled):
  - Aged red-brown industrial brick walls, dark corrugated steel trusses & upper cladding
  - Suspended off-white acoustic ceiling with **18 glowing recessed circular ceiling lamps**
  - Giant luminous frosted **Profilglas daylight window band** along the upper north wall
  - Spectator benches & entrance recess along the south brick wall
- **Complete Obstacle Lineup:**
  - **Foampit** in the west-south corner with wooden containment walls, launch quarter, recessed solid landing floor + **non-colliding 3D foam cubes** so riders sink visually into the foam
  - **Back-West Quarter**, **3.95 m Tall Vert Extension Quarter** & **NW Curved Bowl Corner**
  - **Long continuous North Wall Quarter** with weathered burnt-orange backboard
  - **Center Box Jump + 1.45 m Spine** complex
  - **Street A-Frame Pyramid + Up-Flat-Down Wooden Hubba + Low Manual Pad + Square Flatbar**
  - **East Big Quarter (2.45 m)**, **Tall Angled Wooden Wallride** with dedicated **Hip Bank**, **Mid Quarter**, **Wide Speed Roll-in Bank** & **SE Corner Kicker Bank**
- **Self-contained 1024px HDRP PBR Textures** (`output/textures/`): no external texture copy from Bockenem required.
- **Indoor HDRP Lighting Pipeline**: 18 warm ceiling point lights (Mixed + Baked GI), 5 cool-neutral frosted window daylight fills, emissive lamps & skylight glass, warm neutral indoor HDRI ambient (zero blue cast), indoor clamped Automatic exposure `[4.0..9.5 EV]`, indoor Box Reflection Probe & 3-level Light Probe Grid.

## Build in Unity 2022.3.5f1 (HDRP)

1. Copy into your Unity 2022.3.5f1 HDRP project:
   - `mods/harzroll-bmx-halle/unity-package/Editor/` -> `Assets/HarzrollBMXHalle/Editor/`
   - `mods/harzroll-bmx-halle/output/` -> `Assets/HarzrollBMXHalle/output/`
2. Run **Tools -> BMX Streets -> Harzroll Halle -> Build All (Setup + Bake + Export)** (or CLI `-executeMethod Luuke42.HarzrollBMXHalle.Editor.HarzrollMapBuilder.BuildAll`).
3. Copy `Exports/HarzrollBMXHalle/Harzroll BMX Halle` and `Harzroll BMX Halle.png` into `%USERPROFILE%\Documents\BMX Streets\Maps\`.

## Regenerate Geometry & Textures (Python)

```powershell
cd mods/harzroll-bmx-halle
python generate_park.py
```

## License

Licensed under **CC BY 4.0** (attribution to **Luuke42** required -- see repository `LICENSE` and `CREDITS.md`).
