# Foot Tricks Mod v2.0.0 — Frontjam, Cancan Jam, Footplant Takeoff & Footjam (PC Only)

The major upgrade to **LuukeFootjamMod**! **Foot Tricks Mod (`LuukeFootTricksMod` v2.0.0)** brings **4 authentic, fully mirrored Left & Right BMX foot tricks** to **BMX Streets** with live foot IK, anti-clipping knee poles, surface-raycast fastplants, and realistic jam/endo physics — **with strictly ZERO HUD or trick-name overlays**.

---

## DualShock Controls (`X` = Bottom Face Button / Xbox `A`)

All combos are **100% mirrored for Right & Left foot** and evaluated in strict priority order so buttons never fight:

- **Frontjam:** `R1 + R2 + X` *(Right)* / `L1 + L2 + X` *(Left)* — *(Xbox: `RB + RT + A` / `LB + LT + A`)*
  Active foot reaches **in front of the fork crown** onto the front tread (tracking barspin/x-up angle), knee routed outside the fork/bars, strong lockup & forward-over-bars endo balance.
- **Cancan Jam:** `R1 + X` *(Right)* / `L1 + X` *(Left)* — *(Xbox: `RB + A` / `LB + A`)*
  Active foot swings **high over the top tube to the opposite side of the frame** and jams behind the fork crown while the other foot stays locked on its pedal — zero top-tube clipping!
- **Footplant Takeoff (Fastplant):** `R2 + X` *(Right)* / `L2 + X` *(Left)* — *(Xbox: `RT + A` / `LT + A`)*
  Press while **rolling & grounded** (`≥ 1.8 m/s`) or **airborne within `0.90 m`** of a ground/bank/ramp surface. Raycasts the exact surface normal, plants your shoe cleanly beside the bike, pops chassis + rider synchronously into the air with momentum preserved, and smoothly retracts back to the pedal!
- **Classic Footjam:** `R2 + X` *(Right)* / `L2 + X` *(Left)* — *(Xbox: `RT + A` / `LT + A`)*
  When slow/stopped, stalling on coping, or airborne out of footplant reach: jams behind the fork crown with progressive front-tire braking, coping stall grip, endo pitch, and nose-pivot yaw.

*(Optional keyboard test keys for all 4 tricks left & right included and configurable in `MelonPreferences.cfg`.)*

---

## Highlights
- **Anti-Clipping Dynamic Foot IK & Knee Poles:** Custom transition arcs and `AvatarIKHint` knee routing keep Frontjams outside the fork/bars and Cancan Jams cleanly above the top tube.
- **Zero False Bails & Clean Conflict Guards:** Synchronized multi-body pop physics for Footplant Takeoff plus `10/10` live-verified Harmony guards so `R1`/`L1`/`R2`/`L2`/`X` never trigger conflicting grabs, drifts, reverts, or pedaling while active — and always yield to native `FootJamWhip`, menus, garage, replays, and bails.
- **Clean Screen Guarantee:** Strictly **ZERO** trick banners, combo displays, or HUD overlays (`UnityEngine.IMGUIModule` is not even referenced).
- **Deeply Configurable:** Tune every offset, lift height, brake force, endo angle, footplant speed/pop/boost/cooldown, and keyboard test key under `[LuukeFootTricksMod]` in `UserData\MelonPreferences.cfg`.

---

## Platform & Installation (**PC Only**)
Requires **BMX Streets (PC / Steam)** and **MelonLoader `v0.7.3` (IL2CPP x64 / `.NET 6`)**.

1. Install **MelonLoader `v0.7.3` x64** into your BMX Streets Steam folder and run the game once so `MelonLoader\Il2CppAssemblies\` is generated.
2. **Upgrading from `LuukeFootjamMod`?** Delete `<BMX Streets>\Mods\LuukeFootjamMod.dll` first to avoid duplicates.
3. Extract `LuukeFootTricksMod_modio_pc.zip` into your **BMX Streets** root directory so the plugin sits at:
   `<BMX Streets>\Mods\LuukeFootTricksMod.dll`
4. Launch the game and ride!

To uninstall, simply delete `<BMX Streets>\Mods\LuukeFootTricksMod.dll`.
