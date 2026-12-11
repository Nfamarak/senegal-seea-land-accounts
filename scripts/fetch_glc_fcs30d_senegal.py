#!/usr/bin/env python
"""
GLC_FCS30D -> Senegal LULC series
=================================
Downloads the 5x5 degree tiles covering Senegal from Zenodo and writes
lulc_senegal_<YEAR>_epsg32628.tif for the requested years, on the SAME grid
as the existing rasters so the accounts reconcile exactly.

Source
  Zhang, X., Zhao, T., Xu, H., Liu, W., Wang, J., Chen, X., Liu, L. (2024).
  GLC_FCS30D. Earth Syst. Sci. Data 16, 1353-1381.
  doi:10.5194/essd-16-1353-2024 | data: doi:10.5281/zenodo.8239305  CC-BY-4.0

File layout (per tile, from the GLC_FCS30D User Guide)
  GLC_FCS30D_19851995_5years_<TILE>.tif   3 bands  = 1985, 1990, 1995
  GLC_FCS30D_20002022_<TILE>.tif         23 bands  = 2000 .. 2022

Run on a LOGIN NODE (needs network).

  python fetch_glc_fcs30d_senegal.py --list       # inspect the record first
  python fetch_glc_fcs30d_senegal.py --download   # fetch tiles
  python fetch_glc_fcs30d_senegal.py --build      # mosaic, clip, reproject
"""

import os
import re
import sys
import json
import time
import zipfile
import argparse
import logging
from pathlib import Path

import numpy as np
import pyproj
import requests
import rasterio
from rasterio.merge import merge
from rasterio.warp import reproject, Resampling
import geopandas as gpd

os.environ["PROJ_LIB"] = pyproj.datadir.get_data_dir()
for _d in (Path(os.environ.get("CONDA_PREFIX", "")) / "share" / "gdal",
           Path(sys.prefix) / "share" / "gdal"):
    if _d.exists():
        os.environ["GDAL_DATA"] = str(_d)
        break

# ======================================================================
# Paths and the common reference grid come from paths.py; every year is
# written onto that grid so hectare totals stay comparable across years.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import LULC_DIR, RAW_DIR, adm_path, reference_grid   # noqa: E402

ADM0 = adm_path(0)

ZENODO_RECORD = "8239305"
ZENODO_API = f"https://zenodo.org/api/records/{ZENODO_RECORD}"

# Main series 1990-2020 at 5-year steps, plus the 2020-2022 partial interval.
TARGET_YEARS = [1990, 1995, 2000, 2005, 2010, 2015, 2020, 2022]

FIVE_YEAR_BANDS = {1985: 1, 1990: 2, 1995: 3}          # 19851995_5years file
ANNUAL_BASE_YEAR = 2000                                 # 20002022 file, band 1

NODATA_OUT = 0
TIMEOUT = 300
CHUNK = 8 * 1024 * 1024

RAW_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("glc")


# ======================================================================
def senegal_bbox_wgs84(pad=0.25):
    """Senegal bounds in EPSG:4326, padded."""
    g = gpd.read_file(ADM0).to_crs("EPSG:4326")
    minx, miny, maxx, maxy = g.total_bounds
    return minx - pad, miny - pad, maxx + pad, maxy + pad


def parse_tile(name):
    """
    Extract the 5x5 degree tile origin from a filename.
    Tiles are named by their UPPER-LEFT corner, e.g. W020N20.
    Returns (west, south, east, north) or None.
    """
    m = re.search(r"([EW])(\d{2,3})([NS])(\d{2})", name)
    if not m:
        return None
    ew, lon, ns, lat = m.groups()
    lon = int(lon) * (-1 if ew == "W" else 1)
    lat = int(lat) * (-1 if ns == "S" else 1)
    return (lon, lat - 5, lon + 5, lat)      # UL corner -> full extent


def needed_tiles(bbox):
    """Which 5-degree tile origins intersect the Senegal bbox."""
    minx, miny, maxx, maxy = bbox
    out = set()
    lon0 = int(np.floor(minx / 5.0) * 5)
    lat1 = int(np.ceil(maxy / 5.0) * 5)
    for lon in range(lon0, int(np.ceil(maxx / 5.0) * 5), 5):
        for lat in range(int(np.floor(miny / 5.0) * 5) + 5, lat1 + 5, 5):
            out.add((lon, lat))
    return sorted(out)


def zenodo_files():
    r = requests.get(ZENODO_API, timeout=60)
    r.raise_for_status()
    js = r.json()
    files = []
    for f in js.get("files", []):
        files.append({
            "key": f.get("key") or f.get("filename"),
            "size": f.get("size", 0),
            "url": (f.get("links", {}).get("self")
                    or f.get("links", {}).get("download")),
        })
    return files


def cmd_list():
    bbox = senegal_bbox_wgs84()
    tiles = needed_tiles(bbox)
    log.info("Senegal bbox (padded): %s", tuple(round(v, 3) for v in bbox))
    log.info("tile origins needed (UL corner): %s", tiles)

    files = zenodo_files()
    log.info("Zenodo record %s has %d files", ZENODO_RECORD, len(files))

    wanted, other = [], 0
    for f in files:
        t = parse_tile(f["key"])
        if t is None:
            other += 1
            continue
        w, s, e, n = t
        if not (e <= bbox[0] or w >= bbox[2] or n <= bbox[1] or s >= bbox[3]):
            wanted.append(f)

    print(f"\n{len(wanted)} tile files intersect Senegal:")
    tot = 0
    for f in sorted(wanted, key=lambda x: x["key"]):
        print(f"  {f['key']:<60} {f['size']/1e6:>9.1f} MB")
        tot += f["size"]
    print(f"  {'TOTAL':<60} {tot/1e6:>9.1f} MB")
    print(f"\n({other} non-tile files in the record, e.g. user guide)")
    (RAW_DIR / "zenodo_selection.json").write_text(json.dumps(wanted, indent=2))
    return wanted


def download(f):
    dest = RAW_DIR / f["key"]
    if dest.exists() and dest.stat().st_size == f["size"]:
        log.info("have %s", f["key"])
        return dest
    log.info("downloading %s (%.1f MB)", f["key"], f["size"] / 1e6)
    tmp = dest.with_suffix(dest.suffix + ".part")
    with requests.get(f["url"], stream=True, timeout=TIMEOUT) as r:
        r.raise_for_status()
        with open(tmp, "wb") as fh:
            for chunk in r.iter_content(chunk_size=CHUNK):
                if chunk:
                    fh.write(chunk)
    tmp.rename(dest)
    if f["size"] and dest.stat().st_size != f["size"]:
        raise IOError(f"size mismatch for {f['key']}")
    return dest


def cmd_download():
    wanted = cmd_list()
    got = []
    for f in wanted:
        for attempt in (1, 2, 3):
            try:
                got.append(download(f))
                break
            except Exception as e:
                log.warning("attempt %d failed for %s: %s", attempt, f["key"], e)
                time.sleep(5 * attempt)
        else:
            raise SystemExit(f"could not download {f['key']}")

    # unpack any zips in place
    for p in list(RAW_DIR.glob("*.zip")):
        with zipfile.ZipFile(p) as z:
            z.extractall(RAW_DIR)
        log.info("extracted %s", p.name)
    log.info("%d files ready in %s", len(got), RAW_DIR)


# ======================================================================
def band_for(year):
    """(filename fragment, band index) for a target year."""
    if year in FIVE_YEAR_BANDS:
        return "19851995_5years", FIVE_YEAR_BANDS[year]
    if 2000 <= year <= 2022:
        return "20002022", year - ANNUAL_BASE_YEAR + 1
    raise ValueError(f"year {year} not available in GLC_FCS30D")


def build_year(year, ref):
    frag, band = band_for(year)
    tifs = sorted(p for p in RAW_DIR.rglob("*.tif") if frag in p.name)
    if not tifs:
        raise FileNotFoundError(f"no downloaded tiles matching '{frag}'")

    log.info("%d: %s band %d from %d tile(s)", year, frag, band, len(tifs))

    srcs = [rasterio.open(p) for p in tifs]
    try:
        mosaic, mtransform = merge(srcs, indexes=[band])
    finally:
        for s in srcs:
            s.close()
    mosaic = mosaic[0]

    dest = np.full((ref["height"], ref["width"]), NODATA_OUT, dtype="uint8"
                   if mosaic.max() < 256 else "uint16")
    reproject(
        source=mosaic, destination=dest,
        src_transform=mtransform, src_crs="EPSG:4326",
        dst_transform=ref["transform"], dst_crs=ref["crs"],
        resampling=Resampling.nearest,          # categorical - never bilinear
        src_nodata=0, dst_nodata=NODATA_OUT,
    )

    # clip to ADM0
    from rasterio.features import geometry_mask
    g = gpd.read_file(ADM0).to_crs(ref["crs"])
    inside = geometry_mask([geom for geom in g.geometry],
                           out_shape=dest.shape, transform=ref["transform"],
                           invert=True)
    dest[~inside] = NODATA_OUT

    out = LULC_DIR / f"lulc_senegal_{year}_epsg32628.tif"
    prof = dict(driver="GTiff", height=ref["height"], width=ref["width"],
                count=1, dtype=dest.dtype, crs=ref["crs"],
                transform=ref["transform"], nodata=NODATA_OUT,
                compress="deflate", tiled=True, predictor=2)
    with rasterio.open(out, "w", **prof) as dst:
        dst.write(dest, 1)
        dst.update_tags(
            source="GLC_FCS30D doi:10.5281/zenodo.8239305 (CC-BY-4.0)",
            citation="Zhang et al. 2024 ESSD 16:1353-1381",
            year=str(year), source_band=f"{frag} band {band}",
            resampling="nearest (categorical)")

    codes, counts = np.unique(dest[dest != NODATA_OUT], return_counts=True)
    px_ha = abs(ref["transform"].a * ref["transform"].e) / 10000.0
    log.info("%d: %d classes, %.0f ha", year, len(codes),
             counts.sum() * px_ha)
    return out, {int(c): int(n) for c, n in zip(codes, counts)}, px_ha


def cmd_build(years):
    ref = reference_grid()
    LULC_DIR.mkdir(parents=True, exist_ok=True)
    px_ha = abs(ref["transform"].a * ref["transform"].e) / 10000.0
    log.info("reference grid %dx%d, %.6f ha/px, %s",
             ref["width"], ref["height"], px_ha, ref["crs"])

    summary = {}
    for y in years:
        out, hist, px_ha = build_year(y, ref)
        summary[y] = {"path": str(out),
                      "land_ha": round(sum(hist.values()) * px_ha, 1),
                      "n_classes": len(hist)}

    print("\nyear   land area (ha)   classes")
    base = None
    for y in years:
        s = summary[y]
        d = "" if base is None else f"  ({s['land_ha']-base:+,.0f})"
        print(f"{y}   {s['land_ha']:>14,.1f}   {s['n_classes']:>7}{d}")
        base = s["land_ha"]
    print("\nLand area must be near-identical across years. A large drift "
          "means the clip or the nodata handling differs between tiles.")
    (RAW_DIR / "build_summary.json").write_text(json.dumps(summary, indent=2))


# ======================================================================
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--download", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--years", type=int, nargs="+", default=TARGET_YEARS)
    a = ap.parse_args()

    if a.list:
        cmd_list()
    elif a.download:
        cmd_download()
    elif a.build:
        cmd_build(a.years)
    else:
        ap.print_help()
