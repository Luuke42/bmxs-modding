# Garden Miniramp -- Fictional Backyard Forest Clearing Map (BMX Streets)

Fictional open-source (**CC BY 4.0**, attribution to **Luuke42**) backyard dream miniramp in a German forest clearing for **BMX Streets** (Unity `2022.3.5f1` HDRP).

## Features

- **Dark-Wood Backyard Miniramp** (`13.0 m` wide x `2.05 m` high layout -> `15.0 m` wide x `2.36 m` high at `map_scale = 1.15`):
  - Taller and bigger than Ochtersum's miniramp while keeping its generous wide flow
  - **Spine + Backside Return Quarter** in the center of the west wall (`2.05 m`)
  - **Subbox** (`2.95 m` top coping) on the north section of the west wall
  - Handcrafted **dark-timber wooden railings** (`Holzgelaender`) + side wooden access stairs
  - 20-segment smooth curved transitions + `smooth_curved_normals()`
- **Green Lawn & 2-Story Timber House**: lush backyard grass clearing with a 2-story wood-clad single-family house (`Einfamilienhaus`), slate gable roof, garden terrace, 2nd-floor balcony & dark-framed windows.
- **Dense 360-Degree Real Forest**: **82 real CC-BY-4.0 Sketchfab Spruce & Poplar trees** (`output/foliage_placements.json`) encircling the entire clearing (automatically resolved from `Assets/BockenemSkatepark/output/foliage/` or local `Assets/GardenMiniramp/output/foliage/`).
- **AI-Generated Photorealistic PBR Textures**: custom seamless 1024px HDRP PBR sets for dark stained skatepark plywood, dark framing timber, warm larch house cladding, and lush backyard grass.
- **Subtle `Luuke42` B&W stencil graffiti** tag on the dark wood flank of the miniramp.

## Build in Unity 2022.3.5f1 (HDRP)

1. Copy `mods/garden-miniramp/unity-package/Editor/` -> `Assets/GardenMiniramp/Editor/` and `mods/garden-miniramp/output/` -> `Assets/GardenMiniramp/output/`.
2. Ensure `Assets/BockenemSkatepark/output/foliage/` (for real 3D spruce/poplar trees) and `Assets/BockenemSkatepark/output/textures/bockenem_skybox.png` are present in the Unity project.
3. Run **Tools -> BMX Streets -> Garden Miniramp -> Build All (Setup + Bake + Export)** (CLI: `-executeMethod Luuke42.GardenMiniramp.Editor.GardenMinirampBuilder.BuildAll`).
