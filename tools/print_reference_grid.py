#!/usr/bin/env python
"""
Write config/reference_grid.json from the original 2022 land-cover raster.

    python tools/print_reference_grid.py /path/to/lulc_senegal_2022_epsg32628.tif

Run once, on the machine that holds the original raster, and commit the JSON.
It lets anyone rebuild the rasters on exactly the same grid from the public
GLC_FCS30D tiles (scripts/fetch_glc_fcs30d_senegal.py).
"""
import json
import sys
from pathlib import Path

import rasterio

src = Path(sys.argv[1])
with rasterio.open(src) as r:
    t = r.transform
    grid = {
        "_comment": "Common 30 m grid onto which every land-cover year is "
                    f"written. Taken from {src.name}.",
        "crs": r.crs.to_string(),
        "transform": [t.a, t.b, t.c, t.d, t.e, t.f],
        "width": r.width,
        "height": r.height,
        "pixel_area_ha": abs(t.a * t.e) / 10000.0,
    }
out = Path(__file__).resolve().parents[1] / "config" / "reference_grid.json"
out.write_text(json.dumps(grid, indent=2) + "\n")
print(json.dumps(grid, indent=2))
print(f"-> {out}")
