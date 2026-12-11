#!/usr/bin/env python
"""
SEEA Core Accounts 1, 2 and 3 at ADM0 - ADM3
============================================
Account 1  physical, land cover (agg14)      opening/additions/reductions/closing
Account 2  physical, land use (6 columns)    same
Account 3  monetary, land use                same, plus revaluations row

Structure follows SEEA CF 2012 and the SEEA Technical Note on Land Accounting
(UNSD, 2017):

  * Inland waters are a SEPARATE category (SEEA Table 2 category 2), not part
    of Land.
  * Coastal water is reported separately as a DECLARED EXTENSION; SEEA para 13
    normally excludes it. Totals are given with and without.
  * "Other" combines SEEA 1.6 (other uses) and 1.7 (land not in use) because
    remote sensing cannot establish the institutional arrangements that
    distinguish them (SEEA paras 18-19). Stated, not silent.
  * Revaluations appear explicitly in Account 3, at zero under constant
    prices, rather than being omitted. The NATIONAL Core Account 3 is built
    by summing ADM1, because ADM0's composite built-up price would otherwise
    leak a regional composition effect into the revaluations row.

MONETARY VALUES
  Built-up land is priced REGIONALLY from published price sources (Senegal
  Immobilier observatory, Loger-Dakar, Jiwall). Agriculture, forestry and the
  remaining classes use national values, which is what their sources are.
  Every unit value carries an evidence grade in the output.

  Full source list, conversions and caveats: docs/LAND_VALUES.md

CAVEAT: built-up values price serviced but unbuilt plots, so they are land
prices. SEEA para 90 nonetheless requires servicing infrastructure - a
produced asset - to be netted out. That correction is not applied, so
built-up figures are upper bounds.
"""

import os
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyproj
import rasterio
from rasterio.features import rasterize
import geopandas as gpd

os.environ["PROJ_LIB"] = pyproj.datadir.get_data_dir()
for _d in (Path(os.environ.get("CONDA_PREFIX", "")) / "share" / "gdal",
           Path(sys.prefix) / "share" / "gdal"):
    if _d.exists():
        os.environ["GDAL_DATA"] = str(_d)
        break

# ======================================================================
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import OUT_ROOT, LULC_DIR, adm_path, lulc_path   # noqa: E402

OUT_DIR = Path(os.environ.get("SEEA_ACCOUNTS_DIR", OUT_ROOT / "seea_accounts"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

# ACCOUNTING PERIOD: 2000-2022.
# 1990 and 1995 are EXCLUDED. GLC_FCS30D's five-year product (1985/1990/1995)
# and its annual product (2000-2022) do not share a class set: lucodes
# 51, 71, 72, 81, 91, 121, 140 and 187 are absent before 2000 and account for
# ~173,000 ha at 2000. The 1995-2000 interval is anomalous in every class
# (built-up +11,217 ha/yr against +501 before and +3,317 after), which is a
# reappraisal in SEEA terms (para 84e), not land change. Restricting to the
# annual product gives one consistent class set across four uniform 5-year
# intervals, plus 2020-2022 as a partial interval reported separately.
YEARS   = [2000, 2005, 2010, 2015, 2020, 2022]
PERIODS = [(2000, 2005), (2005, 2010), (2010, 2015), (2015, 2020),
           (2020, 2022)]                                # last = partial
PARTIAL_PERIODS = {(2020, 2022)}
LEVELS  = [0, 1, 2, 3]
NODATA_CODES = [0, 250]
BLOCK = 2048            # rows per pass; bounds memory on the 30 m grid


# ---------------- classification ----------------
CLASS_MAP = {
    10: 2, 11: 2, 20: 2, 12: 3,
    51: 6, 52: 6, 61: 6, 62: 6, 71: 6, 72: 6, 81: 6, 82: 6, 91: 6, 92: 6,
    120: 8, 121: 8, 122: 8, 130: 5,
    140: 10, 150: 10, 152: 10, 153: 10,
    181: 9, 182: 9, 183: 9, 184: 9, 186: 9,
    185: 7, 187: 14, 190: 1,
    200: 11, 201: 11, 202: 11, 210: 13, 220: 12,
}
AGG14_NAME = {
    1: "Artificial surfaces", 2: "Herbaceous crops", 3: "Woody crops",
    4: "Layered crops", 5: "Grassland", 6: "Tree cover", 7: "Mangroves",
    8: "Shrub cover", 9: "Wet shrub/herb", 10: "Sparse natural veg",
    11: "Barren land", 12: "Snow & ice", 13: "Inland water",
    14: "Coastal water & intertidal",
}

INCLUDE_GRASSLAND_IN_AGRICULTURE = (
    os.environ.get("GRASS_AS_AG", "1") == "1")

USE_MAP = {
    2: "Agriculture", 3: "Agriculture", 4: "Agriculture",
    5: "Agriculture" if INCLUDE_GRASSLAND_IN_AGRICULTURE else "Other",
    6: "Forestry", 7: "Forestry",
    1: "Built-up & related",
    9: "Environmental functions",
    8: "Other", 10: "Other", 11: "Other", 12: "Other",
    13: "Inland waters",
    14: "Coastal water (extension)",
}
USE_ORDER = ["Agriculture", "Forestry", "Built-up & related",
             "Environmental functions", "Other", "Inland waters",
             "Coastal water (extension)"]
EXTENSION_USES = {"Coastal water (extension)"}

# ---------------- monetary ----------------
# CURRENCY BASE: FCFA. The XOF is pegged to the euro at 655.957, so any
# FCFA/USD rate moves entirely with EUR/USD - roughly 713 in 2000, 446 in
# 2008, about 575 in 2020 and 610 in 2024. Compiling in USD would import that volatility into a
# Senegalese land account. The account is therefore compiled in constant 2020
# FCFA and converted to USD ONCE, at a single stated rate, for international
# comparison only.
# 575 = 2020 annual average (655.957/1.1422), consistent with the constant-2020
# base; USD-sourced values are invariant, only FCFA-sourced built-up values move.
FX_FCFA_PER_USD = float(os.environ.get("FX_FCFA_PER_USD", "575.0"))

# Constant 2020 FCFA/ha. Non-built-up values are national averages by
# construction (World Bank wealth accounts / national proxies), so applying
# them uniformly across regions is what they represent.
# Agriculture 5,900 USD/ha: World Bank CWON agricultural land wealth
# (55.523 bn, 2020, real chained 2019 USD) / WDI agricultural area 9.43 M ha.
# CORROBORATED by recorded cession transactions on Senhectare, 5,826 - 10,000
# USD/ha at 575 FCFA/USD across Thies and Saint-Louis - the account value sits at the low end
# of observed transactions but firmly within range.
# Discount rate for capitalising annual service flows into asset values.
# 4% is mid-range for long-lived natural assets; SEEA-CF Annex A5.2 discusses
# the choice. Exposed so it can be varied in sensitivity analysis.
DISCOUNT_RATE = float(os.environ.get("DISCOUNT_RATE", "0.04"))

PRICE_BASE_FCFA = {
    # World Bank wealth accounts (55.52 bn / 9.43 M ha), corroborated by
    # recorded cession transactions on Senhectare (5,826-10,000 USD/ha).
    "Agriculture": 5900.0 * FX_FCFA_PER_USD,
    # CWON forest wealth / forestry area, 2020 - the same source, vintage and
    # method as the agricultural value above, and on an identical price basis
    # (real chained 2019 USD). CWON's Senegal agricultural land figure is
    # 55.523 bn, matching the 55.52 bn already used, which confirms both.
    #
    #   timber                    8.884 bn
    #   / forestry area 2020  3,619,456 ha  =  2,455 USD/ha
    #
    # MANGROVES EXCLUDED (revision, Sept 2026). CWON 2024 values mangroves
    # by their coastal flood-risk-reduction benefit (Menendez & Beck, CWON
    # 2024 technical report), i.e. an ecosystem SERVICE, not a land or timber
    # value. Including its 0.957 bn here contradicted the paper's own position
    # that a market-priced land account captures the timber and none of the
    # rest. The denominator keeps mangroves (forestry area = tree cover +
    # mangroves), so mangrove land carries the timber-based forestry price;
    # its protection value belongs to SEEA-EA alongside the other forest
    # ecosystem services below. Previous value: (8.884 + 0.957) / 3,619,456
    # = 2,719 USD/ha.
    #
    # EXCLUDED, deliberately: CWON also values Senegal's forest ecosystem
    # services at 16.034 bn (recreation/hunting/fishing 7.664, water services
    # 5.707, non-wood forest products 2.663) - 1.8x the timber value. Those are
    # non-market flows belonging to SEEA-EA; including them here would double
    # count against the ecosystem accounting this paper argues for.
    "Forestry": 2455.0 * FX_FCFA_PER_USD,     # 8.884e9 / 3,619,456 = 2,454.5
    # Capitalised production value of Senegal River valley humid zones:
    # 17.8 USD/ha/yr (Ly & Zein 2009, IUCN, cited in Manikowski & Strapasson
    # 2016, Frontiers in Environmental Science 4:18) / DISCOUNT_RATE.
    # This is PRODUCTION VALUE ONLY - it excludes flood regulation, carbon,
    # fisheries support and habitat, which SEEA-EA would capture. It is
    # therefore a FLOOR, and a deliberately conservative one: it makes the
    # paper's point about SEEA-CF undervaluation with a sourced number rather
    # than an assumed one.
    "Environmental functions": (17.8 / DISCOUNT_RATE) * FX_FCFA_PER_USD,
    # Rangeland, sparse vegetation and barren land. Agricultural value less a
    # 25-40% discount for land outside agricultural land statistics, per the
    # project's own Annex 2 and Eurostat-OECD practice for thin markets.
    # Midpoint of the documented range.
    "Other": 5900.0 * (1 - 0.325) * FX_FCFA_PER_USD,
    # Inland waters: the LAND component (lakebed, riverbed) has no observable
    # market price - it is not traded. Zero here is SEEA-conformant: inland
    # waters are category 2, distinct from land, and what carries value is the
    # WATER RESOURCE, which has its own SEEA-CF asset account valued by
    # resource rent (see the SEEA-Water manual). A zero land value therefore
    # understates their economic importance rather than denying it: Lac de
    # Guiers alone (17,000-24,000 ha) supplies 45-50% of Dakar's drinking water.
    "Inland waters": 0.0,
    # Coastal water and intertidal areas: not valued as market land. SEEA and
    # CWON treat these through ecosystem asset values, not land prices.
    "Coastal water (extension)": 0.0,
}
PRICE_BASE = PRICE_BASE_FCFA   # alias; all internal arithmetic is in FCFA

# ---------------------------------------------------------------------
# BUILT-UP LAND VALUES - regional, from published price sources
# ---------------------------------------------------------------------
# Held in FCFA; USD/ha = (FCFA/m2) x 10,000 / FX_FCFA_PER_USD (575)
# Full source list, URLs and caveats: docs/LAND_VALUES.md
#
# All sources price "terrain viabilise" - serviced but UNBUILT land - so these
# are land prices, not building values. SEEA para 90 requires servicing (a
# produced asset) to be netted out; that correction is NOT applied, so these
# are upper bounds.

PRICE_GRADE = {
    # A = national wealth accounts, corroborated by recorded transactions
    #     where a land market exists (agriculture; forestry has no market)
    # B = derived from a published estimate by a documented calculation
    # C = proxy, no independent market basis (none remain)
    # D = author estimate, no source (none remain)
    "Agriculture": "A", "Forestry": "A",
    "Environmental functions": "B", "Other": "B",
    "Inland waters": "n/a", "Coastal water (extension)": "n/a",
}

# Values are FCFA/ha, i.e. the source FCFA/m2 x 10,000 - no currency
# conversion, which is how the sources report them.
# Evidence grade:
#   E = published price for that region
#   I = interpolated from neighbouring regions; no region-specific source found
BUILTUP_TIERS = {
    # City-wide 180,000 FCFA/m2 (Jiwall 2020); Diamniadio serviced plots
    # 20,000-50,000 FCFA/m2 (Loger-Dakar). The region spans both markets, so
    # an intermediate value is used: 91,500 FCFA/m2 = 1.59 M USD/ha at 575.
    # Fann prime listing (678,000 FCFA/m2) treated as an outlier.
    "Dakar":       (91_500.0 * 10_000, "E"),
    # Median 25,000 FCFA/m2 over 15 land listings; quartiles 14,444 (periphery)
    # to 30,769 (central). Senegal Immobilier observatory, 5 Aug 2026.
    "Thies":       (25_000.0 * 10_000, "E"),
    "Thiès":       (25_000.0 * 10_000, "E"),
    # 10,000-15,000 FCFA/m2 (Jiwall 2020, Niayes zone). Midpoint.
    "Saint-Louis": (12_500.0 * 10_000, "E"),
    "Louga":       (12_500.0 * 10_000, "E"),
    # Serviced plots 8,000-20,000 FCFA/m2 (Loger-Dakar 2025). Midpoint.
    "Ziguinchor":  (14_000.0 * 10_000, "E"),
}
# Far-interior regions: no region-specific listing series located. Anchored
# below the lowest evidenced value (Louga/Saint-Louis, 12,500 FCFA/m2) and
# near the large-parcel peri-urban transaction at Thienaba (6,000 FCFA/m2,
# EspaceAgro). 6,100 FCFA/m2 = 106,087 USD/ha at 575. Treat as the weakest number in the account.
BUILTUP_TIER_DEFAULT = (6_100.0 * 10_000, "I")

# ADM0 built-up value must equal the sum of the regions. Rather than a
# separate national price, use the built-up-area-weighted mean of the regional
# values, computed at runtime from the ADM1 account.
# ADM0 built-up value must equal the sum of the regions IN EVERY PERIOD. The
# regional composition of built-up land changes over time, so a single
# area-weighted mean taken from one year leaves earlier periods unreconciled.
# Computed per period in __main__ and keyed by closing year.
NATIONAL_BUILTUP_MEAN = 400_000.0 * FX_FCFA_PER_USD   # fallback only; replaced per period at runtime
NATIONAL_BUILTUP_MEAN_BY_YEAR = {}         # {closing_year: fcfa_per_ha}
_CURRENT_CLOSING_YEAR = None

# ---------------------------------------------------------------------
# PRICE BASIS
# ---------------------------------------------------------------------
# constant : constant 2020 FCFA. All change is VOLUME change; revaluations
#            are zero by construction. This is the headline series.
# current  : each year's stock revalued to that year's prices using the
#            GDP deflator. Makes the SEEA Revaluations row live.
#
# CAVEAT, and it is a real one. SEEA-CF adopts SNA market-price principles,
# and the UN land accounts page states that monetary land account values
# change "primarily due to the revaluation of land". No national land price
# index exists for Senegal, so revaluation here is PROXIED by the general
# GDP deflator. Land in a rapidly urbanising economy typically appreciates
# faster than general prices, so the current-price series probably
# UNDERSTATES revaluation. It is reported as a supplementary presentation,
# not as a measurement.
PRICE_MODE = os.environ.get("PRICE_MODE", "constant")
if PRICE_MODE not in ("constant", "current"):
    raise SystemExit("PRICE_MODE must be 'constant' or 'current'")

# Senegal GDP deflator, linked series, rebased to 2020 = 100.
# Source: World Bank WDI NY.GDP.DEFL.ZS.AD, release of 13 July 2026.
# Raw WDI index (base year varies): 2000 69.8606, 2005 78.9242, 2010 93.5586,
# 2015 101.0698, 2020 105.5733, 2022 117.1120. Rebased by dividing by the
# 2020 value. Verified against the downloaded series, not estimated.
GDP_DEFLATOR_2020 = {
    2000: 66.17, 2005: 74.76, 2010: 88.62, 2015: 95.73, 2020: 100.00,
    2022: 110.93,
}

def deflator(year):
    """Price index for `year`, 2020 = 1.0. Identity under constant prices."""
    if PRICE_MODE == "constant":
        return 1.0
    return GDP_DEFLATOR_2020.get(year, 100.0) / 100.0

SCENARIOS = ["reference"]   # sourced regional values; see docs/LAND_VALUES.md


# ======================================================================
def grid():
    with rasterio.open(lulc_path(YEARS[0])) as r:
        return dict(crs=r.crs, transform=r.transform, height=r.height,
                    width=r.width,
                    px_ha=abs(r.transform.a * r.transform.e) / 10000.0)


def code_lut():
    """lucode -> agg14, as a dense array for fast vectorised lookup."""
    lut = np.zeros(256, dtype="uint8")
    for k, v in CLASS_MAP.items():
        lut[k] = v
    return lut


def rasterize_admin(lvl, g):
    gdf = gpd.read_file(adm_path(lvl)).to_crs(g["crs"]).reset_index(drop=True)
    arr = rasterize(((geom, i + 1) for i, geom in enumerate(gdf.geometry)),
                    out_shape=(g["height"], g["width"]),
                    transform=g["transform"], fill=0, dtype="int32")
    meta = {}
    for i in gdf.index:
        adm1 = gdf.at[i, "ADM1_FR"] if "ADM1_FR" in gdf.columns else None
        meta[i + 1] = {
            "pcode": gdf.at[i, f"ADM{lvl}_PCODE"],
            "name":  gdf.at[i, f"ADM{lvl}_FR"],
            "adm1":  adm1 if lvl > 0 else None,
        }
    return arr, meta, gdf


def transitions(y0, y1, admin, g, lut):
    """
    Per-unit agg14 transition counts, computed blockwise.
    Key = admin*10000 + from*100 + to  (fits comfortably in int32).
    """
    acc = {}
    with rasterio.open(lulc_path(y0)) as r0, rasterio.open(lulc_path(y1)) as r1:
        nod0, nod1 = r0.nodata, r1.nodata
        for r in range(0, g["height"], BLOCK):
            h = min(BLOCK, g["height"] - r)
            w0 = rasterio.windows.Window(0, r, g["width"], h)
            a0 = r0.read(1, window=w0)
            a1 = r1.read(1, window=w0)
            ad = admin[r:r + h]

            ok = (ad > 0) & ~np.isin(a0, NODATA_CODES) & ~np.isin(a1, NODATA_CODES)
            if nod0 is not None: ok &= (a0 != nod0)
            if nod1 is not None: ok &= (a1 != nod1)
            if not ok.any():
                continue

            f = lut[a0[ok]].astype("int32")
            t = lut[a1[ok]].astype("int32")
            valid = (f > 0) & (t > 0)
            key = (ad[ok][valid].astype("int32") * 10000
                   + f[valid] * 100 + t[valid])
            uk, cnt = np.unique(key, return_counts=True)
            for k, c in zip(uk.tolist(), cnt.tolist()):
                acc[k] = acc.get(k, 0) + c

    rows = []
    for k, c in acc.items():
        rows.append((k // 10000, (k % 10000) // 100, k % 100, c))
    return pd.DataFrame(rows, columns=["aid", "from_id", "to_id", "n"])


def account_from_transitions(tr, meta, g, group_fn, order):
    """Opening / additions / reductions / closing per unit per category."""
    tr = tr.copy()
    tr["from_g"] = tr.from_id.map(group_fn)
    tr["to_g"] = tr.to_id.map(group_fn)
    tr["ha"] = tr.n * g["px_ha"]

    opening = tr.groupby(["aid", "from_g"]).ha.sum()
    closing = tr.groupby(["aid", "to_g"]).ha.sum()
    same = tr.from_g == tr.to_g
    add = tr[~same].groupby(["aid", "to_g"]).ha.sum()
    red = tr[~same].groupby(["aid", "from_g"]).ha.sum()

    rows = []
    for aid in sorted(tr.aid.unique()):
        m = meta[aid]
        for cat in order:
            o = float(opening.get((aid, cat), 0.0))
            c = float(closing.get((aid, cat), 0.0))
            a = float(add.get((aid, cat), 0.0))
            d = float(red.get((aid, cat), 0.0))
            if o == c == a == d == 0.0:
                continue
            rows.append({
                "pcode": m["pcode"], "name": m["name"], "adm1": m["adm1"],
                "category": cat,
                "opening_ha": round(o, 2), "additions_ha": round(a, 2),
                "reductions_ha": round(d, 2), "closing_ha": round(c, 2),
                "net_change_ha": round(c - o, 2),
            })
    return pd.DataFrame(rows)


def builtup_price(scenario, adm1_name, year=None):
    """
    Returns (fcfa_per_ha, evidence_grade) from the sourced regional table.
    `year` is used only at ADM0, where the national price is an area-weighted
    mean that changes as the regional composition of built-up land changes.
    """
    if adm1_name is None:
        # ADM0 has no region attribute. Use the built-up-area-weighted mean of
        # the regional values for the YEAR BEING PRICED - opening stock at the
        # opening year, closing stock at the closing year. Using one year for
        # both would break period chaining: the same stock at the same date
        # would carry two different prices depending on which period it was
        # viewed from.
        v = NATIONAL_BUILTUP_MEAN_BY_YEAR.get(year, NATIONAL_BUILTUP_MEAN)
        return v, "E/I"
    for key, (val, grade) in BUILTUP_TIERS.items():
        if key.lower() in str(adm1_name).lower():
            return val, grade
    return BUILTUP_TIER_DEFAULT


def account3(acc2, scenario, y0, y1):
    """
    Monetary account, compiled in FCFA and converted to USD once.

    Under PRICE_MODE="constant" every entry uses constant 2020 prices, so all
    change is volume change and revaluations are zero - a volume measure.

    Under "current" the opening stock is valued at opening-year prices and the
    closing stock at closing-year prices. Revaluations are then the residual
    that reconciles them, which is the SNA/SEEA structure:

        closing = opening + additions - reductions + revaluations

    Revaluation is further split into a NEUTRAL holding gain (what the opening
    stock would have gained from general price movement alone) and a REAL
    holding gain (the residual, i.e. land-specific price movement). Under a
    general deflator proxy the real component is zero by construction; the
    column is retained so the decomposition is visible and so a genuine land
    price index can be dropped in later.
    """
    out = acc2.copy()
    p0, p1, grade = [], [], []
    for _, r in out.iterrows():
        if r.category == "Built-up & related":
            v0, gr = builtup_price(scenario, r.adm1, y0)
            v1, _ = builtup_price(scenario, r.adm1, y1)
        else:
            v0 = v1 = PRICE_BASE.get(r.category, 0.0)
            gr = PRICE_GRADE.get(r.category, "?")
        p0.append(v0); p1.append(v1); grade.append(gr)

    out["price_fcfa_ha_opening"] = p0
    out["price_fcfa_ha_closing"] = p1
    out["price_fcfa_ha_2020"] = p1          # retained for reporting
    out["price_evidence"] = grade
    d0, d1 = deflator(y0), deflator(y1)
    out["deflator_opening"] = d0
    out["deflator_closing"] = d1

    # Stocks at their own date's price and deflator, so that the closing stock
    # of one period equals the opening stock of the next. Flows during the
    # period at closing prices, the SNA convention for within-period
    # transactions.
    out["opening_fcfa"] = (out.opening_ha * out.price_fcfa_ha_opening * d0).round(0)
    out["closing_fcfa"] = (out.closing_ha * out.price_fcfa_ha_closing * d1).round(0)
    out["additions_fcfa"] = (out.additions_ha * out.price_fcfa_ha_closing * d1).round(0)
    out["reductions_fcfa"] = (out.reductions_ha * out.price_fcfa_ha_closing * d1).round(0)

    out["revaluations_fcfa"] = (out.closing_fcfa - out.opening_fcfa
                                - out.additions_fcfa + out.reductions_fcfa).round(0)
    # Neutral holding gain: the opening stock revalued by general prices alone.
    out["neutral_holding_gain_fcfa"] = (out.opening_fcfa * (d1 / d0 - 1.0)).round(0)
    out["real_holding_gain_fcfa"] = (out.revaluations_fcfa
                                     - out.neutral_holding_gain_fcfa).round(0)

    # Single conversion for international comparison. USD columns are derived,
    # never the basis of any calculation.
    for c in ("opening", "closing", "additions", "reductions", "revaluations"):
        out[f"{c}_usd"] = (out[f"{c}_fcfa"] / FX_FCFA_PER_USD).round(0)
    out["price_usd_ha"] = (out.price_fcfa_ha_closing / FX_FCFA_PER_USD).round(0)

    out["scenario"] = scenario
    out["price_mode"] = PRICE_MODE
    return out


# ======================================================================
if __name__ == "__main__":
    g = grid()
    lut = code_lut()
    print(f"grid {g['width']}x{g['height']}  {g['px_ha']:.6f} ha/px")
    print(f"price basis: {PRICE_MODE} | FCFA base, converted at "
          f"{FX_FCFA_PER_USD:.0f} FCFA/USD for comparison only")
    print(f"grassland -> {'Agriculture' if INCLUDE_GRASSLAND_IN_AGRICULTURE else 'Other'}")

    have = [p for p in PERIODS
            if lulc_path(p[0]).exists() and lulc_path(p[1]).exists()]
    if not have:
        raise SystemExit(f"no usable period; check {LULC_DIR}")
    print(f"periods: {have}")

    # Built-up-area-weighted national mean, PER YEAR, from the regional price
    # table. Guarantees ADM0 == sum(ADM1) in every period.
    _adm1, _meta1, _ = rasterize_admin(1, g)
    print("national built-up mean, area-weighted by year:")
    for _y in YEARS:
        with rasterio.open(lulc_path(_y)) as _r:
            _lu = _r.read(1)
        _w = _v = 0.0
        for _aid, _m in _meta1.items():
            _ha = float(((_adm1 == _aid) & (_lu == 190)).sum()) * g["px_ha"]
            _p, _ = builtup_price("reference", _m["name"], _y)
            _w += _ha; _v += _ha * _p
        if _w > 0:
            NATIONAL_BUILTUP_MEAN_BY_YEAR[_y] = _v / _w
            print(f"   {_y}  {_v/_w:>13,.0f} FCFA/ha "
                  f"({_v/_w/FX_FCFA_PER_USD:>9,.0f} USD/ha)  over {_w:,.0f} ha")
        del _lu
    del _adm1

    summary = []
    for lvl in LEVELS:
        print(f"\n===== ADM{lvl}")
        admin, meta, gdf = rasterize_admin(lvl, g)
        a1_all, a2_all, a3_all = [], [], []

        for (y0, y1) in have:
            tr = transitions(y0, y1, admin, g, lut)
            tag = f"{y0}-{y1}" + (" (partial)" if (y0, y1) in PARTIAL_PERIODS else "")

            a1 = account_from_transitions(tr, meta, g,
                                          lambda i: AGG14_NAME.get(i, f"?{i}"),
                                          [AGG14_NAME[k] for k in sorted(AGG14_NAME)])
            a1["period"] = tag
            a1_all.append(a1)

            a2 = account_from_transitions(tr, meta, g,
                                          lambda i: USE_MAP.get(i, "Unassigned"),
                                          USE_ORDER)
            a2["period"] = tag
            a2_all.append(a2)

            globals()["_CURRENT_CLOSING_YEAR"] = y1
            for sc in SCENARIOS:
                a3_all.append(account3(a2, sc, y0, y1))

            tot = a2.closing_ha.sum()
            tot_core = a2[~a2.category.isin(EXTENSION_USES)].closing_ha.sum()
            print(f"   {tag:22s} closing {tot:,.0f} ha "
                  f"(excl. coastal {tot_core:,.0f} ha)")
            if lvl == 0:
                summary.append({"period": tag, "closing_ha": round(tot, 1),
                                "closing_ha_excl_coastal": round(tot_core, 1)})

        pd.concat(a1_all).to_csv(OUT_DIR / f"account1_landcover_adm{lvl}.csv", index=False)
        pd.concat(a2_all).to_csv(OUT_DIR / f"account2_landuse_adm{lvl}.csv", index=False)
        pd.concat(a3_all).to_csv(OUT_DIR / f"account3_monetary_adm{lvl}.csv", index=False)
        print(f"   -> account1/2/3_adm{lvl}.csv")

    # ---------------- national monetary comparison ----------------
    a3n = pd.read_csv(OUT_DIR / "account3_monetary_adm0.csv")
    a3r = pd.read_csv(OUT_DIR / "account3_monetary_adm1.csv")
    print("\n===== national land wealth, closing value (bn USD 2020)")
    rows = []
    nat = a3n.groupby("period").closing_fcfa.sum() / FX_FCFA_PER_USD / 1e9
    reg = a3r.groupby("period").closing_fcfa.sum() / FX_FCFA_PER_USD / 1e9
    for per in nat.index:
        n, r = float(nat[per]), float(reg.get(per, np.nan))
        rows.append({"period": per, "adm0_bn": round(n, 2),
                     "adm1_sum_bn": round(r, 2),
                     "reconciliation_pct": round(100 * (n - r) / r, 3)})
    cmp = pd.DataFrame(rows)
    print(cmp.to_string(index=False))
    cmp.to_csv(OUT_DIR / "national_reconciliation.csv", index=False)
    print("\nADM0 and the ADM1 sum should agree: the national built-up price "
          "is the area-weighted mean of the regional values. A non-trivial "
          "gap means the weighting is stale relative to the built-up areas.")

    # value by evidence grade - what the account actually rests on
    last = sorted(a3n.period.unique())[-1]
    ev = (a3n[a3n.period == last]
          .groupby(["price_evidence", "category"]).closing_fcfa.sum()
          / FX_FCFA_PER_USD / 1e9)
    print(f"\n===== value by evidence grade, {last} (bn USD)")
    print(ev.round(2).to_string())
    ev.rename("closing_usd_bn").round(3).to_csv(OUT_DIR / "value_by_evidence_grade.csv")

    # SEEA Core Account 3, national - built by SUMMING ADM1, not by pricing
    # ADM0 directly.
    #
    # ADM0 has no region attribute, so its built-up price is an area-weighted
    # national mean. That mean moves as the regional COMPOSITION of built-up
    # land changes, which under constant prices leaks a composition effect
    # into the revaluations row - where it does not belong. Regional prices
    # are fixed, so the ADM1 sum decomposes cleanly. Totals are identical
    # either way; only the decomposition differs.
    cols = ["opening_fcfa", "additions_fcfa", "reductions_fcfa",
            "revaluations_fcfa", "neutral_holding_gain_fcfa",
            "real_holding_gain_fcfa", "closing_fcfa"]
    rv = (a3r.groupby("period")[cols].sum() / FX_FCFA_PER_USD / 1e9).round(2)
    rv_adm0 = (a3n.groupby("period")[cols].sum() / FX_FCFA_PER_USD / 1e9).round(2)
    print(f"\n===== SEEA Core Account 3, national ({PRICE_MODE} prices, bn USD)")
    print(rv.to_string())
    # values are bn USD: label the columns accordingly in the written file
    rv.rename(columns=lambda c: c.replace("_fcfa", "_usd_bn")).to_csv(
        OUT_DIR / f"account3_national_{PRICE_MODE}.csv")

    # Composition effect: the difference between the two decompositions is
    # entirely the shift in where built-up land sits, and it is a result in
    # its own right rather than an error to be hidden.
    comp = (rv_adm0.revaluations_fcfa - rv.revaluations_fcfa).round(2)
    if comp.abs().max() > 0.005:
        print("\n  built-up composition effect (ADM0 composite price vs "
              "fixed regional prices, bn USD):")
        for per, v in comp.items():
            print(f"    {per:<22} {v:+6.2f}")
        print("    A negative value means built-up expansion in that period "
              "was concentrated in\n    lower-priced regions, so the average "
              "value of a built-up hectare fell.")
        comp.rename("composition_effect_bn_usd").to_csv(
            OUT_DIR / f"builtup_composition_effect_{PRICE_MODE}.csv")

    # Chaining check: closing(t) must equal opening(t+1) in the monetary
    # account, as it does in the physical accounts.
    per = list(rv.index)
    print("\n  monetary chaining, closing(t) vs opening(t+1):")
    worst = 0.0
    for i in range(len(per) - 1):
        c, o = rv.loc[per[i], "closing_fcfa"], rv.loc[per[i + 1], "opening_fcfa"]
        gap = abs(c - o); worst = max(worst, gap)
        print(f"    {per[i]:<22} {c:>8.2f} -> {o:>8.2f}   gap {gap:>5.2f} bn")
    print("    PASS" if worst < 0.01 else f"    ** BREAK: max gap {worst:.2f} bn **")
    if PRICE_MODE == "constant":
        print("\nRevaluations are zero by construction: constant prices mean "
              "all change is volume change. This is a VOLUME measure, not a "
              "full SEEA asset account. Run PRICE_MODE=current for the "
              "current-price presentation.")
    else:
        print("\nRevaluation is proxied by the GDP deflator. The real holding "
              "gain is zero by construction because no national land price "
              "index exists; the column is retained so a genuine index can be "
              "substituted later.")

    pd.DataFrame(summary).to_csv(OUT_DIR / "national_area_by_period.csv", index=False)
    (OUT_DIR / "run_config.json").write_text(json.dumps({
        "grassland_in_agriculture": INCLUDE_GRASSLAND_IN_AGRICULTURE,
        "pixel_area_ha": g["px_ha"], "periods": [f"{a}-{b}" for a, b in have],
        "builtup_tiers_fcfa_ha": {k: v[0] for k, v in BUILTUP_TIERS.items()},
        "builtup_tier_evidence": {k: v[1] for k, v in BUILTUP_TIERS.items()},
        "builtup_tier_default_fcfa_ha": BUILTUP_TIER_DEFAULT[0],
        "national_builtup_mean_by_year": {
            str(k): round(v, 0) for k, v in NATIONAL_BUILTUP_MEAN_BY_YEAR.items()},
        "currency_base": "FCFA (constant 2020); USD derived at a single rate",
        "fx_fcfa_per_usd": FX_FCFA_PER_USD,
        "price_mode": PRICE_MODE,
        "gdp_deflator_2020_100": GDP_DEFLATOR_2020 if PRICE_MODE == "current" else None,
        "revaluation_note": (
            "Under 'constant', revaluations are zero by construction and the "
            "account is a VOLUME measure. Under 'current', revaluation is "
            "proxied by the GDP deflator; no national land price index exists "
            "for Senegal, so the real holding gain cannot be measured and the "
            "series probably understates revaluation."),
        "sources": "see docs/LAND_VALUES.md",
        "price_base_fcfa_ha": PRICE_BASE_FCFA,
        "discount_rate": DISCOUNT_RATE,
        "other_discount_from_agriculture": 0.325,
        "cwon_2020_bn_usd_real_chained_2019": {
            "agricultural_land": 55.523, "timber": 8.884,
            "mangroves_excluded": 0.957,  # flood-protection service value, SEEA-EA
            "forest_recreation_hunting_fishing": 7.664,
            "forest_water_services": 5.707,
            "non_wood_forest_products": 2.663,
            "note": "ecosystem service components EXCLUDED from Core Account 3"},
        "note": "Built-up values derive from serviced-plot listings and "
                "include infrastructure; SEEA para 90 requires land to be "
                "separated from structures. Treat as upper bounds.",
    }, indent=2))
    print(f"\nwrote -> {OUT_DIR}")
