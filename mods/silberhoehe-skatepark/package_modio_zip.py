"""Package the built Skatepark Silberhoehe HDRP map bundle into a mod.io PC ZIP."""
from __future__ import annotations

import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
INSTALL_DIR = r"C:\Users\roese\Documents\BMX Streets\Maps\SilberhoeheSkatepark"
OUT_ZIP = os.path.join(HERE, "output", "SilberhoeheSkatepark_modio_pc.zip")
BUNDLE_KEY = "skatepark silberhoehe"


def main() -> None:
    bundle_path = os.path.join(INSTALL_DIR, f"{BUNDLE_KEY}.bundle")
    manifest_path = os.path.join(INSTALL_DIR, f"{BUNDLE_KEY}.manifest")
    png_path = os.path.join(INSTALL_DIR, f"{BUNDLE_KEY}.png")

    for p in (bundle_path, manifest_path, png_path):
        if not os.path.exists(p):
            raise FileNotFoundError(f"Missing installed map artifact: {p}")

    bundle_size = os.path.getsize(bundle_path)
    manifest_json = json.dumps({
        "maps": {
            BUNDLE_KEY: {
                "version": 1,
                "filename": f"{BUNDLE_KEY}.bundle",
                "size": bundle_size,
            }
        }
    }, indent=2) + "\n"
    version_log_json = json.dumps({
        "versions": {
            BUNDLE_KEY: 1
        }
    }, indent=2) + "\n"

    os.makedirs(os.path.dirname(OUT_ZIP), exist_ok=True)
    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.write(bundle_path, f"{BUNDLE_KEY}.bundle")
        zf.write(manifest_path, f"{BUNDLE_KEY}.manifest")
        zf.write(png_path, f"{BUNDLE_KEY}.png")
        zf.writestr("manifest.json", manifest_json)
        zf.writestr("version_log.json", version_log_json)

    zip_size = os.path.getsize(OUT_ZIP)
    print(f"[Package] Wrote {OUT_ZIP} ({zip_size:,} bytes, bundle={bundle_size:,} bytes)")


if __name__ == "__main__":
    main()
