# Luuke42 Play — Portable Windows PC Edition (v0.2.0)

Native GPU-accelerated Windows PC launcher for **Luuke42 Play** (BMX / Skateboard / MTB / 24" Cruiser / Fixie physics sandbox across all 6 skateparks).

## Quick Start
1. Extract the zip archive anywhere on your PC.
2. Double-click **`Luuke42Play.exe`**.
3. Press **`F11`** for borderless fullscreen, **`F1`–`F5`** to instantly switch between **BMX / Skateboard / MTB / 24" / Fixie**, and **`Esc`** (or **Start** on Gamepad) for live Physics, Garage & Camera Tuning.

## Highlights
- **Zero Installation / Zero Dependencies:** Runs out of the box on Windows 10 & Windows 11 using hardware-accelerated WebGL2, WebAudio, and native Xbox / DualSense Gamepad support.
- **Persistent Settings:** Your custom physics presets, bike paint, peg setup, suspension tuning, and camera settings save automatically to `%LOCALAPPDATA%\Luuke42Play\Profile`.
- **Clean Shutdown:** Embedded localhost asset server terminates automatically when you close the game window.

## Rebuilding from Source
```powershell
powershell -ExecutionPolicy Bypass -File .\desktop\Luuke42Play\build.ps1 -Version v0.2.0
```
