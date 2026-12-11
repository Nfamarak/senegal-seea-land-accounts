#!/usr/bin/env python
"""
Clip global GLC_FCS30D mosaics to Senegal, on ONE common grid
=============================================================
Source : $GLC_SRC/lulc_glc_fcs30d_<YEAR>.tif   (global annual mosaics)
Output : $LULC_DIR/lulc_senegal_<YEAR>_epsg32628.tif

Use this script if you already hold global GLC_FCS30D mosaics; otherwise
fetch_glc_fcs30d_senegal.py downloads the tiles from Zenodo and builds the
same rasters on the same grid.

Why not the existing clipping notebook: it clips in the source CRS and lets
each year keep its own extent. Every year here is warped onto the SAME
reference grid (the existing 2022 raster), so pixel counts are directly
comparable and hectare totals reconcile across the accounts.

Categorical data -> nearest-neighbour resampling only.
GLC_FCS30D fill codes 0 and 250 are treated as nodata.
"""

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj
import rasterio
import rasterio.mask
import rasterio.transform
from rasterio.warp import reproject, Resampling
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
import geopandas as gpd

# ======================================================================
# SETTINGS
# ======================================================================
# Paths come from paths.py (environment variables SEEA_BASE, LULC_DIR, ...).
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import BASE, LULC_DIR, adm_path, reference_grid   # noqa: E402

SRC_DIR = Path(os.environ.get("GLC_SRC", BASE / "glc_global"))

# Set GLC_OUT to a separate folder to compare a rebuild with existing rasters
# before replacing them.
OUT_DIR = Path(os.environ.get("GLC_OUT", LULC_DIR))

BOUNDARY = Path(os.environ.get("GLC_ADM0", adm_path(0)))
BOUNDARY_FALLBACK = Path(os.environ.get("GLC_ADM0_ALT", "/nonexistent"))

# MODE:
#   "main"   2000-2020 in uniform 5-year steps + the 2020-2022 partial
#            interval. This is the account series.
#   "annual" 1990, 1995, then every year 2000-2022. For the transient-change
#            diagnostic (sum of annual gross change vs interval gross change)
#            and for breakpoint testing on built-up. NOT the account series -
#            year-on-year differences are dominated by classification noise.
#   "all"    everything available, 1985 onward.
MODE = os.environ.get("GLC_MODE", "main")

_SERIES = {
    # Account series. 1990/1995 excluded - see the class-set discontinuity
    # note in seea_accounts_all_scales.py.
    "main":   [2000, 2005, 2010, 2015, 2020, 2022],
    # Retained for the discontinuity evidence, not for accounting.
    "prediscontinuity": [1990, 1995, 2000],
    "annual": [1990, 1995] + list(range(2000, 2023)),
    "all":    [1985, 1990, 1995] + list(range(2000, 2023)),
}
if MODE not in _SERIES:
    raise SystemExit(f"GLC_MODE must be one of {list(_SERIES)}")
YEARS = _SERIES[MODE]

# --years 1995 2000 ...  overrides MODE. Used by the fetch-clip-delete loop,
# which holds only one 21 GB global raster on disk at a time.
if "--years" in sys.argv:
    i = sys.argv.index("--years")
    YEARS = [int(v) for v in sys.argv[i + 1:] if v.lstrip("-").isdigit()]
    if not YEARS:
        raise SystemExit("--years needs at least one 4-digit year")
    MODE = "explicit"

FILL_CODES = [0, 250]
NODATA_OUT = 0

OUT_DIR.mkdir(parents=True, exist_ok=True)


def src_path(year):
    return SRC_DIR / f"lulc_glc_fcs30d_{year}.tif"


def load_boundary(target_crs):
    p = BOUNDARY if BOUNDARY.exists() else BOUNDARY_FALLBACK
    if not p.exists():
        raise FileNotFoundError(f"No boundary found. Tried:\n  {BOUNDARY}\n  {BOUNDARY_FALLBACK}")
    print(f"boundary: {p.name}")
    g = gpd.read_file(p)
    g = g.set_geometry(g.geometry.buffer(0))          # fix minor topology
    return g.to_crs(target_crs)


# ======================================================================
# 0. INVENTORY - look before leaping
# ======================================================================
print("=" * 74)
print(f"SOURCE INVENTORY  |  MODE={MODE}  |  {len(YEARS)} year(s)")
print("=" * 74)
available = []
for y in YEARS:
    p = src_path(y)
    if not p.exists():
        print(f"  {y}  MISSING  {p.name}")
        continue
    with rasterio.open(p) as r:
        print(f"  {y}  {r.crs} res={r.res[0]:.6g} "
              f"size={r.width}x{r.height} dtype={r.dtypes[0]} "
              f"nodata={r.nodata}")
    available.append(y)

if not available:
    raise SystemExit("No source rasters found - check SRC_DIR.")

# Reference grid. Every output inherits this CRS/transform/shape.
REF = reference_grid()
REF_PX_HA = abs(REF["transform"].a * REF["transform"].e) / 10000.0
print(f"\nreference grid: {REF['width']}x{REF['height']}  "
      f"{REF_PX_HA:.6f} ha/px  {REF['crs']}")
print("NOTE: pixel area is measured, not assumed. Use this value in the\n"
      "      accounts instead of a nominal 0.09.\n")

senegal = load_boundary(REF["crs"])
inside = geometry_mask([geom for geom in senegal.geometry],
                       out_shape=(REF["height"], REF["width"]),
                       transform=REF["transform"], invert=True)
print(f"ADM0 covers {inside.sum():,} of {inside.size:,} reference pixels "
      f"({100*inside.sum()/inside.size:.1f}%)\n")


# ======================================================================
# 1. CLIP + WARP EACH YEAR ONTO THE REFERENCE GRID
# ======================================================================
def build(year):
    """
    Windowed read. The source is a 1,296,000 x 648,000 global raster; a full
    read would need ~840 GB. Only the blocks covering Senegal are fetched,
    which matters especially when SRC_DIR is an rclone mount.
    """
    p = src_path(year)
    with rasterio.open(p) as src:
        # reference-grid bounds -> source CRS, padded for reprojection edges
        tr = pyproj.Transformer.from_crs(REF["crs"], src.crs, always_xy=True)
        b = rasterio.transform.array_bounds(
            REF["height"], REF["width"], REF["transform"])   # (w,s,e,n)
        xs, ys = [], []
        for x, y in ((b[0], b[1]), (b[0], b[3]), (b[2], b[1]), (b[2], b[3])):
            X, Y = tr.transform(x, y)
            xs.append(X); ys.append(Y)
        pad = 0.05
        dx = (max(xs) - min(xs)) * pad
        dy = (max(ys) - min(ys)) * pad
        win = from_bounds(min(xs) - dx, min(ys) - dy,
                          max(xs) + dx, max(ys) + dy,
                          src.transform).round_offsets().round_lengths()

        arr = src.read(1, window=win, boundless=True,
                       fill_value=src.nodata if src.nodata is not None else 0)
        win_tr = src.window_transform(win)
        print(f"       window {arr.shape[1]}x{arr.shape[0]} "
              f"of {src.width}x{src.height}")

        dest = np.zeros((REF["height"], REF["width"]), dtype=arr.dtype)
        reproject(
            source=arr, destination=dest,
            src_transform=win_tr, src_crs=src.crs,
            dst_transform=REF["transform"], dst_crs=REF["crs"],
            resampling=Resampling.nearest,      # categorical - never bilinear
            src_nodata=src.nodata, dst_nodata=NODATA_OUT,
        )

    dest[~inside] = NODATA_OUT                  # clip to ADM0
    for c in FILL_CODES:
        if c != NODATA_OUT:
            dest[dest == c] = NODATA_OUT

    out = OUT_DIR / f"lulc_senegal_{year}_epsg32628.tif"
    prof = dict(driver="GTiff", height=REF["height"], width=REF["width"],
                count=1, dtype=dest.dtype, crs=REF["crs"],
                transform=REF["transform"], nodata=NODATA_OUT,
                compress="LZW", tiled=True, BIGTIFF="IF_SAFER")
    with rasterio.open(out, "w", **prof) as dst:
        dst.write(dest, 1)
        dst.update_tags(
            year=str(year), source=str(p),
            dataset="GLC_FCS30D (Zhang et al. 2024, ESSD 16:1353-1381)",
            resampling="nearest (categorical)",
            grid="common reference grid (see paths.py)",
            pixel_area_ha=f"{REF_PX_HA:.8f}")

    codes, counts = np.unique(dest[dest != NODATA_OUT], return_counts=True)
    return out, dict(zip(codes.tolist(), counts.tolist()))


print("=" * 74)
print("BUILDING")
print("=" * 74)
hist = {}
for y in available:
    out, h = build(y)
    hist[y] = h
    print(f"  {y}  ->  {out.name}   {len(h)} classes   "
          f"{sum(h.values())*REF_PX_HA:,.0f} ha")


# ======================================================================
# 2. QA - land area must be near-constant across years
# ======================================================================
print("\n" + "=" * 74)
print("QA: LAND AREA BY YEAR")
print("=" * 74)
rows = []
for y in available:
    tot = sum(hist[y].values()) * REF_PX_HA
    rows.append({"year": y, "land_ha": round(tot, 1),
                 "n_classes": len(hist[y])})
qa = pd.DataFrame(rows)
qa["dev_pct"] = (100 * (qa.land_ha - qa.land_ha.median()) /
                 qa.land_ha.median()).round(3)
print(qa.to_string(index=False))
spread = qa.land_ha.max() - qa.land_ha.min()
print(f"\nspread: {spread:,.1f} ha "
      f"({100*spread/qa.land_ha.median():.3f}% of median)")
if 100 * spread / qa.land_ha.median() > 0.1:
    print("WARNING: land area is not constant across years. Nodata handling\n"
          "         or the clip differs between source rasters - investigate\n"
          "         before building accounts on these.")

# class areas per year, for the accounts and for a quick sanity read
allc = sorted({c for h in hist.values() for c in h})
tbl = pd.DataFrame({y: {c: hist[y].get(c, 0) * REF_PX_HA for c in allc}
                    for y in available}).round(1)
tbl.index.name = "lucode"
tbl.to_csv(OUT_DIR / "class_area_ha_by_year.csv")
print(f"\nclass areas -> {OUT_DIR / 'class_area_ha_by_year.csv'}")

qa.to_csv(OUT_DIR / "qa_land_area_by_year.csv", index=False)

missing = [y for y in YEARS if y not in available]
if missing:
    print("\n" + "!" * 74)
    print(f"MISSING YEARS: {missing}")
    print("All 26 GLC_FCS30D time steps exist in the project Drive folder")
    print("(1985, 1990, 1995, then annual 2000-2022). Copy the missing")
    print(f"lulc_glc_fcs30d_<YEAR>.tif files into {SRC_DIR} and re-run.")
    print("!" * 74)
else:
    print("\nAll requested years built.")
    if MODE == "main":
        print("Series: 2000-05-10-15-20 (four uniform 5-year intervals)")
        print("        + 2020-2022 as a partial interval, reported separately.")
    elif MODE == "annual":
        print("Annual series built. Use for the transient-change diagnostic")
        print("and breakpoint testing - NOT as the account structure.")
