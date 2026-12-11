"""
Shared paths and reference grid for the Senegal SEEA land accounts.

Every script reads its locations from here, so the repository runs anywhere
by setting environment variables rather than editing code.

    SEEA_BASE   root of the data tree          (default: <repo>/data)
    LULC_DIR    land-cover rasters             (default: $SEEA_BASE/lulc)
    BOUND_DIR   OCHA COD-AB boundary shapefiles (default: $SEEA_BASE/boundaries)
    RAW_DIR     downloaded GLC_FCS30D tiles     (default: $SEEA_BASE/glc_fcs30d_raw)
    SEEA_OUT    outputs                         (default: $SEEA_BASE/outputs)

Reference grid
--------------
All land-cover years are written onto ONE grid so that pixel counts, and
therefore hectares, are directly comparable across years. The grid is read
from LULC_DIR/lulc_senegal_2022_epsg32628.tif when that raster exists, and
otherwise from config/reference_grid.json, so a new user can rebuild the
rasters from the public GLC_FCS30D tiles without the original file.
"""

import json
import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

BASE = Path(os.environ.get("SEEA_BASE", REPO / "data"))
LULC_DIR = Path(os.environ.get("LULC_DIR", BASE / "lulc"))
BOUND_DIR = Path(os.environ.get("BOUND_DIR", BASE / "boundaries"))
RAW_DIR = Path(os.environ.get("RAW_DIR", BASE / "glc_fcs30d_raw"))
OUT_ROOT = Path(os.environ.get("SEEA_OUT", BASE / "outputs"))

# OCHA Common Operational Datasets, Senegal, ANAT release of 20 May 2024
ADM_STEM = "sen_admbnda_adm{lvl}_anat_20240520.shp"
REFERENCE_RASTER = LULC_DIR / "lulc_senegal_2022_epsg32628.tif"
REFERENCE_GRID_JSON = REPO / "config" / "reference_grid.json"


def adm_path(lvl):
    return BOUND_DIR / ADM_STEM.format(lvl=lvl)


def lulc_path(year):
    return LULC_DIR / f"lulc_senegal_{year}_epsg32628.tif"


def reference_grid():
    """CRS, affine transform, width and height of the common grid."""
    import rasterio
    from affine import Affine

    if REFERENCE_RASTER.exists():
        with rasterio.open(REFERENCE_RASTER) as r:
            return dict(crs=r.crs, transform=r.transform,
                        height=r.height, width=r.width)
    if not REFERENCE_GRID_JSON.exists():
        raise SystemExit(
            f"No reference grid: neither {REFERENCE_RASTER} nor "
            f"{REFERENCE_GRID_JSON} exists.")
    g = json.loads(REFERENCE_GRID_JSON.read_text())
    if g.get("width") in (None, 0) or g.get("transform") in (None, []):
        raise SystemExit(
            f"{REFERENCE_GRID_JSON} has not been filled in. See README.md, "
            "'Reference grid'.")
    return dict(crs=rasterio.crs.CRS.from_string(g["crs"]),
                transform=Affine(*g["transform"][:6]),
                height=int(g["height"]), width=int(g["width"]))
