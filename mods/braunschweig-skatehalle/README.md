# Skatehalle Braunschweig ("Why'O'Land" / SC Walhalla e.V.)

Photorealistic indoor **BMX Streets** (HDRP) custom map and Three.js browsergame level faithfully recreating the ~1,800 m² indoor skate & BMX hall **Why'O'Land** operated by **SC Walhalla e.V.** at **Böcklerstraße 30, 38102 Braunschweig, Germany**.

## Highlights
- **Real-world architecture (48 m × 36 m -> 55.2 m × 41.4 m at 1.15x BMX Streets flow scale):**
  - Scuffed dark charcoal industrial concrete floor with faded yellow factory lane stripes
  - Whitewashed masonry perimeter walls with dark lower dado, blue-grey vertical I-beam pilasters, and terracotta-red overhead crane rails
  - Exposed ochre-yellow steel lattice roof trusses, pitched corrugated roof deck with real daylight skylight strips, and 15 hanging linear industrial shop lights
  - Authentic **SC Walhalla Cafeteria & Upper Mezzanine Gallery** lined with upright used skateboard decks, PA speakers, benches, and green exit signage
  - **Walhalla Concert / DJ Stage** with stage wedges, amp cabinets, and *"WALHALLA 37 / WHY'O'LAND"* backdrop banner
- **Signature Riding Zones:**
  - **Endless Quarter & Corner Bowls:** Continuous North wall transition linking NW & NE curved corner bowls, a C1 waterfall roll-up to 2.75 m, and a 3.60 m vert extension with burgundy backboard
  - **East Launch Wall:** 2.80 m speed roll-in, 2.65 m big BMX quarter with 3.45 m subbox, and SE bank-to-wallride
  - **Central BMX Jumpbox & Twin-Hubba Funbox Line:** Wide launch-to-landing BMX jumpbox with 90° South transfer hip, 1.55 m spine, and Why'O'Land's signature twin-hubba pyramid funbox with A-frame rail
  - **West Wooden Miniramp:** 8.2 m wide halfpipe with 2.25 m raised extension and 1.65 m spine transfer straight into the NW bowl
  - **South Street Plaza:** Two-tier manual pad & curb, 5 m flatbar, Euro-gap / 4-stair / down-rail bank combo, plus street bank & quarter

## Build Pipeline
1. Procedural solid mesh & spline generation:
   ```powershell
   C:\Users\roese\Documents\Modding\.playwright-venv\Scripts\python.exe generate_park.py
   ```
2. Blender 5.3 photorealistic PBR textures, 3D hall props & browsergame GLB export:
   ```powershell
   & "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python-exit-code 1 --python blender_upgrade_braunschweig.py
   ```
3. Unity `2022.3.62f2` HDRP + MashBox SDK build & install via `BraunschweigSkatehalleMapBuilder.BuildAndInstallAll()`.

## License
Created by **Luuke42** — CC BY 4.0.
