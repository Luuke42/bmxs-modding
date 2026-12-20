# Luuke Footjam Mod — Standalone Left & Right Footjams (PC Only)

Add **authentic standalone Left and Right Footjams** to **BMX Streets** with live foot-IK onto the front tire behind the fork crown, progressive front-tire jam braking, and controllable endo / nose-pivot balance — **with zero HUD or trick-name overlays**.

---

## Controls
- **Right Footjam:** `R2 + Cross (X)` *(PlayStation)* / `RT + A` *(Xbox)*
- **Left Footjam:** `L2 + Cross (X)` *(PlayStation)* / `LT + A` *(Xbox)*
- **Optional Face Button Mode:** Switch `ButtonMode = "West"` in `UserData\MelonPreferences.cfg` to use `Square` *(PS)* / `X` *(Xbox)* instead.
- **Optional Keyboard Test Keys:** `]` *(Right Footjam)* / `[` *(Left Footjam)* — toggleable via `KeyboardTestEnabled`.

---

## Features
- **Live Dynamic Foot IK:** Smoothly blends only the active foot off the pedal onto the steered front tire crown behind the fork crown, while keeping the opposite foot planted firmly on its pedal.
- **Real Front-Tire Jam Braking & Endo Physics:** Progressive front-wheel braking/lockup and tuned nose-pivot balance for flat footjams, quarterpipe footjam stalls, ledge taps, and smooth hop-outs.
- **Native Game Integration:** Live-verified against BMX Streets IL2CPP (`7/7` symbols, `5/5` Harmony patches). Automatically yields outside riding (menus, customization garage, replays, bails, or native `FootJamWhip`).
- **Clean Screen Guarantee:** Strictly **no trick banners, no combo text, no HUD overlays**.
- **Fully Configurable:** Tune trigger threshold, brake strength, endo pitch strength/angle, IK blend speed, tire offsets, and button mode in `UserData\MelonPreferences.cfg` (`[LuukeFootjamMod]`).

---

## Platform & Installation (**PC Only**)
Requires **BMX Streets (PC / Steam)** and **MelonLoader `v0.7.3` (IL2CPP x64 / `.NET 6`)**.

1. Install **MelonLoader `v0.7.3` x64** into your BMX Streets Steam folder and run the game once so `MelonLoader\Il2CppAssemblies\` is generated.
2. Extract `LuukeFootjamMod_modio_pc.zip` into your **BMX Streets** root directory so the plugin sits at:
   `<BMX Streets>\Mods\LuukeFootjamMod.dll`
3. Start the game and ride!

To uninstall, simply delete `<BMX Streets>\Mods\LuukeFootjamMod.dll`.
