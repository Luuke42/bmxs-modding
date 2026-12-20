# LuukeFootjamMod (BMX Streets — PC / MelonLoader IL2CPP)

Standalone **Left & Right Footjam** plugin for **BMX Streets** (PC only) powered by **MelonLoader v0.7.3 (IL2CPP x64, `.NET 6`)**.

- **`R2 + X` (`Right Trigger + South`)** — **Right Footjam**: smoothly blends the **right foot IK** off the right pedal onto the front tire crown right behind the fork crown, keeps the left foot planted on the pedal, and engages progressive front-tire jam braking with controllable endo/nose-pivot balance.
- **`L2 + X` (`Left Trigger + South`)** — **Left Footjam**: exact mirror image with the **left foot IK** on the front tire crown and the right foot planted on the pedal.
- **No UI / No Trick Overlays:** strictly zero on-screen trick names, banners, combo lines, or HUD overlays.

## Requirements
- **BMX Streets (PC / Steam, Unity 2022.3 IL2CPP x64)**
- **MelonLoader `v0.7.3` (Open-Beta / `.NET 6`, IL2CPP x64)** installed into the game root (`C:\Program Files (x86)\Steam\steamapps\common\BMX Streets\`)

## Installation
1. Install **MelonLoader** (`v0.7.3` x64) into your **BMX Streets** game folder (launch once so `MelonLoader\Il2CppAssemblies\` is generated).
2. Copy `Mods\LuukeFootjamMod.dll` into:
   ```
   <BMX Streets>\Mods\LuukeFootjamMod.dll
   ```
3. Launch **BMX Streets** normally.

## Uninstall
Delete `<BMX Streets>\Mods\LuukeFootjamMod.dll` (and optionally remove the `[LuukeFootjamMod]` section in `UserData\MelonPreferences.cfg`).

## Controls (Default)
| Action | PlayStation | Xbox | Keyboard Test Key |
|---|---|---|---|
| **Right Footjam** | `R2 + Cross (X)` | `RT + A` | `]` (`RightBracket`) |
| **Left Footjam** | `L2 + Cross (X)` | `LT + A` | `[` (`LeftBracket`) |

> Set `ButtonMode = "West"` in `UserData\MelonPreferences.cfg` to switch the face button from `South` (PS Cross / Xbox A) to `West` (PS Square / Xbox X).

Automatically yields/disables outside active riding (menus, customization garage, replays, ragdoll/bails, or when native `FootJamWhip` triggers).

## Configuration (`UserData\MelonPreferences.cfg` — `[LuukeFootjamMod]`)
| Key | Default | Description |
|---|---|---|
| `Enabled` | `true` | Master toggle for standalone Left/Right Footjam |
| `ButtonMode` | `"South"` | Face button: `"South"` (PS Cross / Xbox A) or `"West"` (PS Square / Xbox X) |
| `TriggerThreshold` | `0.35` | Analog trigger pull required for `R2` / `L2` (`0.10–0.95`) |
| `BrakeStrength` | `28.0` | Front-tire jam braking force (`5.0–80.0`) |
| `EndoPitchStrength` | `1.0` | Forward pitch / endo balance torque multiplier (`0.0–2.5`) |
| `MaxEndoPitchDeg` | `48.0` | Maximum nose-down angle before pitch assist stabilizes (`15.0–70.0`) |
| `IkBlendSpeed` | `11.0` | Foot IK blend speed between pedal and front tire (`2.0–30.0`) |
| `TireOffsetUp` | `0.055` | Vertical offset above tire radius (m, `-0.05–0.20`) |
| `TireOffsetBack` | `0.02` | Rearward offset behind fork crown (m, `-0.08–0.15`) |
| `KeyboardTestEnabled` | `true` | Enable keyboard test keys without a gamepad |
| `KeyboardRightKey` | `"RightBracket"` | Unity InputSystem Key name for Right Footjam test hold |
| `KeyboardLeftKey` | `"LeftBracket"` | Unity InputSystem Key name for Left Footjam test hold |
| `DebugLogging` | `false` | Log state transitions to `MelonLoader\Latest.log` (never draws on screen) |

## Technical Details (Live-Verified IL2CPP Hooks)
Verified against BMX Streets `Assembly-CSharp.dll` via MelonLoader `v0.7.3`:
- **Symbols verified (`7/7`):** `VehicleController.LocalDriverVehicle`, `WheelPhysics.LockUp`, `WheelPhysics.AddBrakeForceRealistic`, `UnityIKLimb._goalPosition`, `VehicleAnimationInputHandler._timeAtFootJamTrigger`, `PlayerInputBehaviour.FrontBrakeInput`, `GameLoopService.State`
- **Harmony patches bound (`5/5`):**
  - `UnityIKLimb.UpdateIK(bool)` (postfix)
  - `VehicleAnimationInputHandler.FootJamWhip()` (postfix)
  - `VehicleAnimationInputHandler.FaceButtonCombo(FaceButtonComboID)` (postfix)
  - `VehicleController.Accelerate(float)` (prefix)
  - `VehicleController.SetFingerBrakeInputs(float, float)` (prefix)

## Building From Source
```powershell
.\build.ps1
```
Uses Unity `2022.3.62f2`'s bundled `.NET` Roslyn compiler (`csc.dll`) against `MelonLoader\net6\` and `MelonLoader\Il2CppAssemblies\`, outputting `output\LuukeFootjamMod.dll` (`0 errors, 0 warnings`).
