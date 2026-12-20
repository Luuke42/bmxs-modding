# Foot Tricks Mod (`LuukeFootTricksMod`) — BMX Streets (PC / MelonLoader IL2CPP)

**Version:** `v2.0.0` *(replaces `LuukeFootjamMod v1.0.0`)*

Standalone **Foot Tricks** plugin for **BMX Streets** (PC only) powered by **MelonLoader `v0.7.3` (IL2CPP x64, `.NET 6`)**, adding **4 fully mirrored Left & Right foot tricks** using the **DualShock layout (`X` = bottom face button = `Gamepad.buttonSouth` / Xbox `A`)** with dynamic foot IK, anti-clipping knee poles, realistic physics, and **strictly ZERO on-screen HUD or trick-name overlays**.

---

## Included Tricks (Fully Mirrored Left & Right)

Evaluated in strict priority order (most buttons first so combos never conflict):

1. **Frontjam — `R1 + R2 + X` (Right) / `L1 + L2 + X` (Left)**
   - Active foot reaches forward **in front of the fork crown onto the front/top-front tread of the front tire**, dynamically tracking barspin/x-up steering angle while the opposite foot stays solidly on its pedal.
   - Dedicated wide outward transition arc + forward-outward knee pole hint so the leg never clips through the fork blades or handlebars.
   - Strong front-wheel lockup, progressive front-tire jam braking, aggressive forward-over-bars endo pitch balance, coping stall damping, and responsive left-stick nose-pivot yaw.

2. **Cancan Jam — `R1 + X` (Right) / `L1 + X` (Left)**
   - **Right Cancan Jam (`R1 + X`):** Right foot swings **over the top tube to the left (opposite) side of the frame** and jams onto the front tire behind the fork crown, while the left foot stays planted on the left pedal.
   - **Left Cancan Jam (`L1 + X`):** Exact mirror — left foot swings **over the top tube to the right side of the frame** and jams behind the fork crown while the right foot stays on the right pedal.
   - High `sin(t * π)` top-tube clearance arc (both entering and retracting) plus high opposite-side knee pole hint so thigh and shin never clip through the top tube or downtube.
   - Engages front-wheel lockup, jam braking, endo pitch, and nose-pivot yaw.

3. **Footplant Takeoff (Rolling & Low-Air Fastplant) — `R2 + X` (Right) / `L2 + X` (Left)**
   - Triggered on a fresh `R2 + X` / `L2 + X` press while **rolling & grounded** (`ForwardSpeed >= FootplantMinSpeed`, default `1.8 m/s`) OR while **airborne within `0.90 m`** of a ground, bank, or ramp surface beneath the bike.
   - Raycasts downward/outward on the active side (filtering out bike and rider colliders) to lock the exact surface contact point and normal, plants the active shoe sole flat onto the ground during a crisp push-off window (`~0.08–0.12 s`), and applies a **synchronized velocity-change pop impulse** to chassis, rider seat, and wheels (preserving forward speed with subtle lean away from the planted foot and zero false bails).
   - Extends cleanly off the surface during liftoff follow-through (`~0.12 s`) and smoothly retracts back onto the pedal in mid-air, with cooldown + hold-latch preventing double-bounces.

4. **Classic Footjam — `R2 + X` (Right) / `L2 + X` (Left)**
   - Triggered when slow/stopped (`ForwardSpeed < FootplantMinSpeed`), stalling on coping, or airborne out of ground footplant reach.
   - Smoothly jams the active foot behind the fork crown onto the steered front tire with progressive front-tire braking, coping stall damping, controllable endo pitch, and nose-pivot yaw.

---

## Controls Summary

| Trick | Priority | DualShock (Right / Left) | Xbox (Right / Left) | Keyboard Test Keys (Right / Left) |
|---|---|---|---|---|
| **Frontjam** | 1 (3 buttons) | `R1 + R2 + X` / `L1 + L2 + X` | `RB + RT + A` / `LB + LT + A` | `.` (`Period`) / `,` (`Comma`) |
| **Cancan Jam** | 2 (2 buttons) | `R1 + X` / `L1 + X` | `RB + A` / `LB + A` | `'` (`Quote`) / `;` (`Semicolon`) |
| **Footplant Takeoff** *(rolling ≥ 1.8 m/s or air ≤ 0.90 m)* | 3 (2 buttons, fresh press) | `R2 + X` / `L2 + X` | `RT + A` / `LT + A` | `=` (`Equals`) / `-` (`Minus`) |
| **Classic Footjam** *(slow / coping / high air)* | 4 (2 buttons) | `R2 + X` / `L2 + X` | `RT + A` / `LT + A` | `]` (`RightBracket`) / `[` (`LeftBracket`) |

> Automatically yields/disables outside active riding (menus, customization garage, replays, ragdoll/bails, or whenever native `FootJamWhip` triggers).
> **Zero HUD Guarantee:** Strictly no trick banners, trick-name overlays, combo text, or IMGUI rendering (`UnityEngine.IMGUIModule` is not referenced).

---

## Requirements & Installation

- **BMX Streets (PC / Steam, Unity 2022.3 IL2CPP x64)**
- **MelonLoader `v0.7.3` (`.NET 6`, IL2CPP x64)** installed into your game folder (`C:\Program Files (x86)\Steam\steamapps\common\BMX Streets\`).

### Install / Upgrade
1. Install **MelonLoader `v0.7.3` x64** into your **BMX Streets** folder and launch once so `MelonLoader\Il2CppAssemblies\` is generated.
2. **If upgrading from `LuukeFootjamMod`:** delete `<BMX Streets>\Mods\LuukeFootjamMod.dll` so there are no duplicate mods.
3. Extract `LuukeFootTricksMod_modio_pc.zip` into your **BMX Streets** root directory (or copy `LuukeFootTricksMod.dll` directly) so the plugin sits at:
   ```
   <BMX Streets>\Mods\LuukeFootTricksMod.dll
   ```
4. Launch **BMX Streets** and ride.

### Uninstall
Delete `<BMX Streets>\Mods\LuukeFootTricksMod.dll` (and optionally remove the `[LuukeFootTricksMod]` section in `UserData\MelonPreferences.cfg`).

---

## Configuration (`UserData\MelonPreferences.cfg` — `[LuukeFootTricksMod]`)

| Key | Default | Description |
|---|---|---|
| `Enabled` | `true` | Master toggle for all 4 Foot Tricks |
| `TriggerThreshold` | `0.35` | Analog trigger pull required for `R2` / `L2` combos (`0.10–0.95`) |
| `BrakeStrength` | `28.0` | Front-tire jam braking force (`5.0–80.0`) |
| `EndoPitchStrength` | `1.0` | Forward pitch / endo balance torque multiplier (`0.0–2.5`) |
| `MaxEndoPitchDeg` | `48.0` | Maximum nose-down angle before pitch assist stabilizes (`15.0–70.0`) |
| `IkBlendSpeed` | `11.0` | Foot IK transition speed (`2.0–30.0`) |
| `TireOffsetUp` | `0.055` | Classic Footjam vertical offset above tire radius (m, `-0.05–0.20`) |
| `TireOffsetBack` | `0.02` | Classic Footjam rearward offset behind fork crown (m, `-0.08–0.15`) |
| `FrontjamOffsetUp` | `0.025` | Frontjam vertical offset above tire radius (m, `-0.08–0.20`) |
| `FrontjamOffsetForward` | `0.035` | Frontjam extra forward offset in front of fork crown (m, `-0.08–0.20`) |
| `CancanCrossOffset` | `0.085` | Cancan Jam lateral cross-over offset onto opposite side (m, `0.02–0.22`) |
| `CancanLiftHeight` | `0.30` | Cancan Jam peak top-tube clearance lift arc (m, `0.10–0.55`) |
| `FootplantMinSpeed` | `1.8` | Minimum rolling speed (m/s) for grounded Footplant Takeoff (`0.3–10.0`) |
| `FootplantPopImpulse` | `5.8` | Synchronized upward pop velocity on Footplant Takeoff (m/s, `2.0–12.0`) |
| `FootplantForwardBoost` | `0.85` | Forward push-off boost along riding tangent (m/s, `0.0–4.0`) |
| `FootplantSideOffset` | `0.34` | Lateral distance beside bike for surface plant raycast (m, `0.15–0.65`) |
| `FootplantCooldown` | `0.45` | Cooldown between consecutive Footplants (s, `0.15–1.50`) |
| `KeyboardTestEnabled` | `true` | Enable keyboard test bindings for all 4 Left & Right tricks |
| `KeyRightFootjam` / `KeyLeftFootjam` | `"RightBracket"` / `"LeftBracket"` | Classic Footjam test keys (`]` / `[`) |
| `KeyRightCancanJam` / `KeyLeftCancanJam` | `"Quote"` / `"Semicolon"` | Cancan Jam test keys (`'` / `;`) |
| `KeyRightFrontjam` / `KeyLeftFrontjam` | `"Period"` / `"Comma"` | Frontjam test keys (`.` / `,`) |
| `KeyRightFootplant` / `KeyLeftFootplant` | `"Equals"` / `"Minus"` | Footplant Takeoff test keys (`=` / `-`) |
| `DebugLogging` | `false` | Log state transitions to `MelonLoader\Latest.log` (never draws on screen) |

---

## Technical Details (Live-Verified IL2CPP Hooks)

Verified live against BMX Streets `Assembly-CSharp.dll` via MelonLoader `v0.7.3`:
- **Live IL2CPP symbols verified (`12/12`):** `VehicleController.LocalDriverVehicle`, `WheelPhysics.LockUp`, `WheelPhysics.AddBrakeForceRealistic`, `UnityIKLimb._goalPosition`, `VehicleAnimationInputHandler._timeAtFootJamTrigger`, `PlayerInputBehaviour.FrontBrakeInput`, `PlayerInputBehaviour.ReadTrickMask`, `VehicleController.OverrideNotGroundedForTime`, `VehicleBalancePID.MarkHoppedTime`, `VehicleController.Drift`, `VehicleController.Revert`, `GameLoopService.State`.
- **Harmony patches bound (`10/10`):**
  1. `UnityIKLimb.UpdateIK(bool)` *(postfix — live Foot IK + knee pole hints)*
  2. `VehicleAnimationInputHandler.FootJamWhip()` *(postfix — yields to native FootJamWhip)*
  3. `VehicleAnimationInputHandler.FaceButtonCombo(FaceButtonComboID)` *(postfix — yields to `JamWhip`)*
  4. `VehicleController.Accelerate(float)` *(prefix — suppresses stock `X` pedaling while active)*
  5. `VehicleController.SetFingerBrakeInputs(float, float)` *(prefix — suppresses front/rear finger brakes as needed)*
  6. `VehicleController.Brake(float)` *(prefix — prevents stock brake conflict while active)*
  7. `VehicleController.Drift(bool)` *(prefix — prevents `R1`/`L1` drift conflict during combos)*
  8. `VehicleController.Revert(bool)` *(prefix — prevents `R1`/`L1` revert conflict during combos)*
  9. `VehicleController.ExtraLean(float)` *(prefix — prevents `R1`/`L1` bumper lean during Cancan/Frontjam)*
  10. `PlayerInputBehaviour.ReadTrickMask()` *(postfix — prevents stock `R1`/`L1`/`R2`/`L2` air grabs/trick sets fighting active Foot Tricks)*

---

## Building From Source

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 -Install
```

Compiles with Unity `2022.3.62f2`'s Roslyn compiler (`-warn:4 -warnaserror+ -optimize+ -deterministic+`) against `MelonLoader\net6\` and `MelonLoader\Il2CppAssemblies\`, producing `output\LuukeFootTricksMod.dll` (`0 errors, 0 warnings`).
