#!/usr/bin/env python
"""
Publication figures for the Senegal SEEA land accounts
======================================================
    python figures.py                     # English  -> outputs/figures/
    LANG_FIG=fr python figures.py         # French   -> outputs/figures_fr/
    python figures.py --only F1 S3        # a subset
    FIG_OUT=/some/dir python figures.py   # explicit output directory

MAIN TEXT
  F1  Area share vs value share            the paper's central claim
  F2  National land wealth by evidence grade
  F3  Land use trajectories 2000-2022, indexed
  F4  Transition heatmap, 14x14, log-scaled
  F5  Subnational land wealth (ADM2 choropleth, 2 panels)
  F6  GLC_FCS30D class-set discontinuity at 2000   [methodological]

SUPPLEMENTARY
  S1  Sankey of land-use flows 2000 -> 2022
  S2  Core Account 3 waterfall, per period
  S3  Additions vs reductions by class and period
  S4  Built-up composition effect
  S5  Regional built-up price vs built-up area
  S6  Transition heatmaps per period (2x3 panel)

Figures that need inputs not yet produced are skipped with a note rather
than failing, so this runs at any stage of the analysis.
"""

import os
import sys
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm, ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

sys.path.insert(0, str(Path(__file__).parent))
from figstyle import (apply_style, save, panel_label, SINGLE_COL, DOUBLE_COL,
                      COVER_COLORS, USE_COLORS, GRADE_COLORS,
                      USE_ORDER, GREY, LIGHT,
                      LANG, t, cover_name, cover_short, use_name, grade_label, num, pct)

from paths import OUT_ROOT, LULC_DIR, BOUND_DIR   # noqa: E402
# Default to the CONSTANT-price run. Figures label axes "constant 2020", so
# reading the shared seea_accounts directory (which holds whichever run went
# last) silently mislabels every monetary panel.
ACC  = Path(os.environ.get("ACC_DIR",
                           OUT_ROOT / "seea_accounts_constant"))
LULC = LULC_DIR
BND  = BOUND_DIR
# Output directory. Defaults to figures/ in English and figures_fr/ in French
# so the two language sets never overwrite one another. Override with FIG_OUT.
_default_out = "figures" if LANG != "fr" else "figures_fr"
OUT  = Path(os.environ.get("FIG_OUT", OUT_ROOT / _default_out))
OUT.mkdir(parents=True, exist_ok=True)

# FIG_TITLES=0 drops headline titles (journal versions carry them in captions)
HEADLINES = os.environ.get("FIG_TITLES", "1") != "0"

LAST = "2020-2022 (partial)"
FIRST = "2000-2005"
PERIODS = ["2000-2005", "2005-2010", "2010-2015", "2015-2020", LAST]
YEARS = [2000, 2005, 2010, 2015, 2020, 2022]          # accounting period
# The 1990 and 1995 rasters exist on disk but sit on the other side of the
# GLC_FCS30D class-set break (see F6). PANEL_YEARS=all renders the full
# product span for the supplementary discontinuity argument.
YEARS_ALL = [1990, 1995] + YEARS
PANEL_YEARS = YEARS_ALL if os.environ.get("PANEL_YEARS") == "all" else YEARS

AGG14_NAME = {
    1: "Artificial surfaces", 2: "Herbaceous crops", 3: "Woody crops",
    4: "Layered crops", 5: "Grassland", 6: "Tree cover", 7: "Mangroves",
    8: "Shrub cover", 9: "Wet shrub/herb", 10: "Sparse natural veg",
    11: "Barren land", 12: "Snow & ice", 13: "Inland water",
    14: "Coastal water & intertidal",
}
# agg14 -> SEEA land use. Mirrors USE_MAP in seea_accounts_all_scales.py.
# GRASS_AS_AG must match the account run being illustrated.
GRASS_AS_AG = os.environ.get("GRASS_AS_AG", "1") != "0"
USE_MAP = {
    2: "Agriculture", 3: "Agriculture", 4: "Agriculture",
    5: "Agriculture" if GRASS_AS_AG else "Other",
    6: "Forestry", 7: "Forestry",
    1: "Built-up & related",
    9: "Environmental functions",
    8: "Other", 10: "Other", 11: "Other", 12: "Other",
    13: "Inland waters",
    14: "Coastal water (extension)",
}

CLASS_MAP = {10: 2, 11: 2, 20: 2, 12: 3, 51: 6, 52: 6, 61: 6, 62: 6, 71: 6,
             72: 6, 81: 6, 82: 6, 91: 6, 92: 6, 120: 8, 121: 8, 122: 8,
             130: 5, 140: 10, 150: 10, 152: 10, 153: 10, 181: 9, 182: 9,
             183: 9, 184: 9, 186: 9, 185: 7, 187: 14, 190: 1, 200: 11,
             201: 11, 202: 11, 210: 13, 220: 12}


def need(*paths):
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        print(f"  SKIP - missing {[Path(m).name for m in missing]}")
        return False
    return True


# =====================================================================
def F1_area_vs_value():
    """Dumbbell: share of area against share of value, by land use."""
    f2 = ACC / "account2_landuse_adm0.csv"
    f3 = ACC / "account3_monetary_adm0.csv"
    if not need(f2, f3):
        return
    a2 = pd.read_csv(f2); a3 = pd.read_csv(f3)
    ha = a2[a2.period == LAST].set_index("category").closing_ha
    val = a3[a3.period == LAST].groupby("category").closing_usd.sum()
    d = pd.DataFrame({"area": 100 * ha / ha.sum(),
                      "value": 100 * val / val.sum()}).reindex(USE_ORDER).dropna()
    d = d.sort_values("value")

    fig, ax = plt.subplots(figsize=(DOUBLE_COL, 0.46 * DOUBLE_COL))
    y = np.arange(len(d))
    for i, (_, r) in enumerate(d.iterrows()):
        ax.plot([r.area, r.value], [i, i], color=LIGHT, lw=3.2, zorder=1,
                solid_capstyle="round")
    ax.scatter(d.area, y, s=55, color=GREY, zorder=3,
               label=t("Share of national land area"))
    ax.scatter(d.value, y, s=55,
               color=[USE_COLORS.get(c, GREY) for c in d.index],
               edgecolor="white", linewidth=0.9, zorder=4,
               label=t("Share of national land wealth"))

    # Label each point at its OWN position, offset away from the other point.
    for i, (c, r) in enumerate(d.iterrows()):
        a_side = -1 if r.area <= r.value else 1
        v_side = -a_side
        if abs(r.area - r.value) < 1.2:        # too close to label both cleanly
            ax.annotate(f"{pct(r.area, 2)} / {pct(r.value)}",
                        (max(r.area, r.value), i), xytext=(8, 0),
                        textcoords="offset points", ha="left", va="center",
                        fontsize=6.8, color=GREY)
            continue
        ax.annotate(pct(r.area, 2), (r.area, i), xytext=(8 * a_side, 0),
                    textcoords="offset points",
                    ha="left" if a_side > 0 else "right", va="center",
                    fontsize=6.8, color=GREY)
        ax.annotate(pct(r.value), (r.value, i), xytext=(8 * v_side, 0),
                    textcoords="offset points",
                    ha="left" if v_side > 0 else "right", va="center",
                    fontsize=7.2, fontweight="bold",
                    color=USE_COLORS.get(c, GREY))

    ax.set_yticks(y); ax.set_yticklabels([use_name(i) for i in d.index])
    ax.set_xlabel(t("Share of national total (%)"))
    ax.set_xlim(-6, max(d.value.max(), d.area.max()) * 1.20)
    ax.legend(loc="lower right", ncol=1)
    ax.grid(axis="x", zorder=0)
    if HEADLINES:
        ax.set_title(t("Land area and land wealth are differently distributed"),
                     loc="left", pad=10)

    if "Built-up & related" in d.index:
        bu = d.loc["Built-up & related"]
        yi = list(d.index).index("Built-up & related")
        ax.annotate(t("{a}% of the land,\n{b}% of the wealth")
                    .replace("{a}", num(bu.area, 2)).replace("{b}", num(bu.value, 0)),
                    xy=(bu.value, yi), xycoords="data",
                    xytext=(0.52, 0.42), textcoords="axes fraction",
                    fontsize=7.5, color="#C4281B", ha="left", va="center",
                    arrowprops=dict(arrowstyle="->", color="#C4281B", lw=0.8,
                                    connectionstyle="arc3,rad=-0.25"))
    save(fig, OUT / "F1_area_vs_value_share")


def F2_evidence_grade():
    f3 = ACC / "account3_monetary_adm0.csv"
    if not need(f3):
        return
    a3 = pd.read_csv(f3)
    mode = a3.price_mode.iloc[0] if "price_mode" in a3.columns else "constant"
    if mode != "constant":
        print(f"  WARNING: reading a '{mode}'-price run. Axis will be labelled "
              "accordingly, but the paper reports constant prices.")
    d = (a3[a3.period == LAST].groupby(["price_evidence", "category"])
         .closing_usd.sum() / 1e9).reset_index()
    order = ["A", "B", "E/I", "E", "I", "C", "D"]
    d["price_evidence"] = pd.Categorical(d.price_evidence, order, ordered=True)
    d = d.sort_values("price_evidence")

    fig, ax = plt.subplots(figsize=(DOUBLE_COL, 0.26 * DOUBLE_COL))
    left = 0.0
    total = d.closing_usd.sum()
    small = []
    for _, r in d.iterrows():
        w = r.closing_usd
        ax.barh(0, w, left=left, height=0.5,
                color=GRADE_COLORS.get(r.price_evidence, GREY),
                edgecolor="white", linewidth=1.2)
        if w / total > 0.05:
            ax.text(left + w / 2, 0, f"{use_name(r.category)}\n{num(w)} " + t("bn"),
                    ha="center", va="center", fontsize=7,
                    color="white" if r.price_evidence in ("A", "B") else "#222")
        else:
            small.append((left + w / 2, r.category, w))
        left += w
    # Segments too thin to label in place get a leader line below the bar.
    for i, (x, cat, w) in enumerate(small):
        ax.annotate(f"{use_name(cat)}  {num(w, 2)} " + t("bn"), xy=(x, -0.25),
                    xytext=(x, -0.34 - 0.06 * i), ha="center", va="top",
                    fontsize=6.5, color=GREY,
                    arrowprops=dict(arrowstyle="-", color=GREY, lw=0.5))
    ax.set_xlim(0, left * 1.02)
    ax.set_ylim(-0.42 - 0.06 * max(0, len(small) - 1), 0.42)
    ax.set_yticks([])
    ax.set_xlabel(t("National land wealth (billion USD, {mode} 2020 prices)")
                  .replace("{mode}", t(mode)))
    ax.spines["left"].set_visible(False)
    handles = [Patch(facecolor=GRADE_COLORS[g], label=grade_label(g))
               for g in order if g in set(d.price_evidence.astype(str))]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.42),
              ncol=2, columnspacing=1.4)
    if HEADLINES:
        ax.set_title(t("What the monetary account rests on"), loc="left", pad=8)
    save(fig, OUT / "F2_evidence_grade")


def F3_trajectories():
    f2 = ACC / "account2_landuse_adm0.csv"
    if not need(f2):
        return
    a2 = pd.read_csv(f2)
    op = a2[a2.period == FIRST].set_index("category").opening_ha
    rows = {2000: op}
    for p in PERIODS:
        y = int(p.split("-")[1][:4])
        rows[y] = a2[a2.period == p].set_index("category").closing_ha
    d = pd.DataFrame(rows).reindex(USE_ORDER).dropna(how="all")
    idx = d.div(d[2000], axis=0) * 100

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.40 * DOUBLE_COL))
    for c in idx.index:
        if c.startswith("Coastal"):
            continue
        ax1.plot(idx.columns, idx.loc[c], marker="o", ms=3.2,
                 color=USE_COLORS.get(c, GREY), label=use_name(c))
    ax1.axhline(100, color=GREY, lw=0.6, ls=":")
    ax1.set_ylabel(t("Index, 2000 = 100")); ax1.set_xlabel(t("Year"))
    ax1.grid(axis="y"); panel_label(ax1, "a")
    ax1.set_title(t("Relative change"), loc="left")

    net = (d[2022] - d[2000]).drop(index=[c for c in d.index
                                          if c.startswith("Coastal")],
                                   errors="ignore").sort_values()
    ax2.barh(range(len(net)), net.values / 1000,
             color=["#C4281B" if v < 0 else "#1E6B3A" for v in net.values],
             height=0.6)
    ax2.set_yticks(range(len(net))); ax2.set_yticklabels([use_name(i) for i in net.index])
    ax2.axvline(0, color=GREY, lw=0.6)
    ax2.set_xlabel(t("Net change 2000–2022 (thousand ha)"))
    ax2.grid(axis="x"); panel_label(ax2, "b")
    ax2.set_title(t("Absolute change"), loc="left")
    ax1.legend(loc="upper left", ncol=2, fontsize=6.5)
    fig.suptitle(t("A stable land system with one fast-growing category"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save(fig, OUT / "F3_land_use_trajectories")


def _transition_matrix(y0, y1):
    import rasterio
    lut = np.zeros(256, dtype="uint8")
    for k, v in CLASS_MAP.items():
        lut[k] = v
    with rasterio.open(LULC / f"lulc_senegal_{y0}_epsg32628.tif") as r:
        a0 = r.read(1); px = abs(r.transform.a * r.transform.e) / 10000
    with rasterio.open(LULC / f"lulc_senegal_{y1}_epsg32628.tif") as r:
        a1 = r.read(1)
    ok = ~np.isin(a0, [0, 250]) & ~np.isin(a1, [0, 250])
    g0, g1 = lut[a0], lut[a1]
    ok &= (g0 > 0) & (g1 > 0)
    key = g0[ok].astype("int32") * 100 + g1[ok].astype("int32")
    uk, cnt = np.unique(key, return_counts=True)
    ids = sorted(AGG14_NAME)
    M = pd.DataFrame(0.0, index=[AGG14_NAME[i] for i in ids],
                     columns=[AGG14_NAME[i] for i in ids])
    for k, c in zip(uk.tolist(), cnt.tolist()):
        M.iloc[ids.index(k // 100), ids.index(k % 100)] = c * px
    return M.loc[(M.sum(1) > 0), (M.sum(0) > 0)]


def F4_heatmap():
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return
    M = _transition_matrix(2000, 2022)
    # diagonal swamps everything; write into a fresh array (pandas >= 3
    # returns read-only .values under copy-on-write)
    _a = M.to_numpy(dtype=float, copy=True)
    np.fill_diagonal(_a, np.nan)
    Off = pd.DataFrame(_a, index=M.index, columns=M.columns)

    fig, ax = plt.subplots(figsize=(DOUBLE_COL * 0.72, DOUBLE_COL * 0.62))
    vmax = np.nanmax(Off.values)
    im = ax.imshow(Off.values, cmap="viridis",
                   norm=LogNorm(vmin=max(1.0, np.nanmin(Off.values[Off.values > 0])),
                                vmax=vmax))
    ax.set_xticks(range(len(M.columns))); ax.set_xticklabels([cover_name(c) for c in M.columns], rotation=45, ha="right")
    ax.set_yticks(range(len(M.index))); ax.set_yticklabels([cover_name(i) for i in M.index])
    ax.set_xlabel(t("Land cover in 2022")); ax.set_ylabel(t("Land cover in 2000"))
    for i in range(len(M.index)):
        ax.add_patch(plt.Rectangle((i - .5, i - .5), 1, 1, facecolor="#F5F5F5",
                                   edgecolor="white", lw=0.5, zorder=2))
    cb = fig.colorbar(im, ax=ax, shrink=0.75, pad=0.02)
    cb.set_label(t("Area converted (ha, log scale)"))
    if HEADLINES:
        ax.set_title(t("Gross transitions 2000–2022\ndiagonal (unchanged) masked"),
                     loc="left", pad=8)
    save(fig, OUT / "F4_transition_heatmap")


def F5_choropleth():
    f3 = ACC / "account3_monetary_adm2.csv"
    shp = BND / "sen_admbnda_adm2_anat_20240520.shp"
    if not need(f3, shp):
        return
    try:
        import geopandas as gpd
        import mapclassify  # noqa - required for scheme="quantiles"
    except ImportError as e:
        print(f"  SKIP - {e}. quantile mapping needs geopandas + mapclassify")
        return
    a3 = pd.read_csv(f3)
    d = a3[a3.period == LAST]
    tot = d.groupby("pcode").closing_usd.sum()
    ha = d.groupby("pcode").closing_ha.sum()
    bu = d[d.category == "Built-up & related"].groupby("pcode").closing_usd.sum()
    g = gpd.read_file(shp).rename(columns={"ADM2_PCODE": "pcode"})
    g["wealth_per_ha"] = g.pcode.map(tot / ha)
    g["builtup_share"] = 100 * g.pcode.map(bu) / g.pcode.map(tot)

    # Quantile classification: Dakar is ~180x the median on wealth per hectare,
    # so a linear scale collapses every other departement into one colour.
    # Legends sit BELOW each map - placed inside they cover the Casamance.
    fig, axes = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.60 * DOUBLE_COL))
    for ax, col, lab, cmap, letter, fmt in [
            (axes[0], "wealth_per_ha", t("Land wealth (USD per ha)"), "viridis",
             "a", "{:,.0f}"),
            (axes[1], "builtup_share", t("Built-up share of departmental wealth (%)"),
             "magma_r", "b", "{:.0f}")]:
        g.plot(column=col, cmap=cmap, scheme="quantiles", k=6,
               linewidth=0.25, edgecolor="white", ax=ax, legend=True,
               legend_kwds={"loc": "upper center", "bbox_to_anchor": (0.5, -0.02),
                            "ncol": 3, "fontsize": 5.5, "title": lab,
                            "title_fontsize": 6.5, "frameon": False,
                            "handlelength": 1.0, "handleheight": 0.9,
                            "columnspacing": 0.8, "labelspacing": 0.35})
        ax.set_axis_off(); panel_label(ax, letter, dx=0.0, dy=1.02)
        # Name the extreme in the corner - an arrow to Dakar crosses the map.
        top = g.loc[g[col].idxmax()]
        nm = top.get("ADM2_FR", "")
        ax.text(0.02, 0.02, f"{t('highest')}: {nm}, {fmt.format(top[col])}",
                transform=ax.transAxes, fontsize=6.5, color=GREY,
                ha="left", va="bottom")
    fig.suptitle(t("Land wealth is concentrated where land is scarce"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.95])
    save(fig, OUT / "F5_subnational_choropleth")


def F6_discontinuity():
    """
    The methodological figure: eight GLC_FCS30D classes appear only from 2000,
    and the 1995-2000 interval is anomalous in every class. This is why the
    accounting period starts at 2000.
    """
    f = LULC / "class_area_ha_by_year.csv"
    if not need(f):
        return
    d = pd.read_csv(f, index_col=0)
    d.columns = [int(c) for c in d.columns]
    if 1990 not in d.columns:
        print("  SKIP - needs the 1990/1995 rasters (GLC_MODE=prediscontinuity)")
        return
    appear = [c for c in d.index if d.loc[c, [1990, 1995]].sum() == 0
              and d.loc[c, 2000] > 0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.38 * DOUBLE_COL))
    for c in d.index:
        col = "#C4281B" if c in appear else LIGHT
        z = 3 if c in appear else 1
        ax1.plot(d.columns, d.loc[c] / 1000, color=col, lw=1.1 if z == 3 else 0.7,
                 zorder=z, marker="o", ms=2.5 if z == 3 else 0)
    ax1.axvline(2000, color=GREY, ls="--", lw=0.8)
    ax1.annotate(t("five-year product\n← | →\nannual product"), (2000, ax1.get_ylim()[1]*0.72),
                 ha="center", fontsize=6.5, color=GREY)
    ax1.set_yscale("log"); ax1.set_ylabel(t("Class area (thousand ha, log)"))
    ax1.set_xlabel(t("Year")); panel_label(ax1, "a")
    ax1.set_title(t("{n} classes appear only from 2000")
                  .replace("{n}", str(len(appear))), loc="left")

    agg = {}
    lut = {k: AGG14_NAME[v] for k, v in CLASS_MAP.items()}
    for c in d.index:
        n = lut.get(c)
        if n:
            agg[n] = agg.get(n, 0) + d.loc[c]
    A = pd.DataFrame(agg).T
    rate = A.diff(axis=1).iloc[:, 1:].div(np.diff(A.columns), axis=1)
    for c in rate.index:
        if c.startswith(("Snow", "Coastal")):
            continue
        ax2.plot([f"{a}–{b}" for a, b in zip(A.columns[:-1], A.columns[1:])],
                 rate.loc[c] / 1000, marker="o", ms=3,
                 color=COVER_COLORS.get(c, GREY), label=c)
    ax2.axvspan(0.6, 1.4, color="#C4281B", alpha=0.10, zorder=0)
    ax2.annotate(t("1995–2000\nanomalous in\nevery class"), (1, ax2.get_ylim()[1]*0.6),
                 ha="center", fontsize=6.5, color="#C4281B")
    ax2.axhline(0, color=GREY, lw=0.6)
    ax2.set_ylabel(t("Annualised change (thousand ha/yr)"))
    ax2.tick_params(axis="x", rotation=45)
    ax2.legend(ncol=2, fontsize=6); panel_label(ax2, "b")
    ax2.set_title(t("Rate discontinuity"), loc="left")
    fig.suptitle(t("A class-set break at 2000 defines the accounting period"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.93])
    save(fig, OUT / "F6_class_discontinuity")


# =====================================================================
# SUPPLEMENTARY
# =====================================================================
def S1_sankey():  # noqa: local names must not shadow t(), num(), pct()
    """
    Land-use flows 2000 -> 2022. Included because reviewers ask for it, but
    read the heatmap (F4) for actual numbers: a Sankey shows shape, not
    magnitude, and small flows are unreadable at any sensible width.
    """
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return
    M = _transition_matrix(2000, 2022)
    USE = {"Herbaceous crops": "Agriculture", "Woody crops": "Agriculture",
           "Layered crops": "Agriculture", "Grassland": "Agriculture",
           "Tree cover": "Forestry", "Mangroves": "Forestry",
           "Artificial surfaces": "Built-up", "Wet shrub/herb": "Environmental",
           "Shrub cover": "Other", "Sparse natural veg": "Other",
           "Barren land": "Other", "Snow & ice": "Other",
           "Inland water": "Inland waters",
           "Coastal water & intertidal": "Coastal water"}
    U = M.groupby(USE).sum().T.groupby(USE).sum().T
    cats = [c for c in ["Agriculture", "Forestry", "Built-up", "Environmental",
                        "Other", "Inland waters", "Coastal water"] if c in U.index]
    U = U.loc[cats, cats]

    col = {"Agriculture": "#E8C34A", "Forestry": "#1E6B3A", "Built-up": "#C4281B",
           "Environmental": "#5AC8D8", "Other": "#BFAE9B",
           "Inland waters": "#2B6CB0", "Coastal water": "#7FB3D5"}
    left_tot, right_tot = U.sum(1), U.sum(0)
    total = left_tot.sum()
    gap = total * 0.012

    fig, ax = plt.subplots(figsize=(DOUBLE_COL * 0.8, DOUBLE_COL * 0.55))
    # vertical nudge for thin categories, alternating so labels do not stack
    thin_off = {c: (i - 1) for i, c in enumerate(cats)}
    ly, ry, lpos, rpos = 0.0, 0.0, {}, {}
    for c in cats:
        lpos[c] = (ly, ly + left_tot[c]); ly += left_tot[c] + gap
        rpos[c] = (ry, ry + right_tot[c]); ry += right_tot[c] + gap
    for c in cats:
        for x, pos in ((0.0, lpos), (1.0, rpos)):
            ax.fill_between([x, x + 0.045], pos[c][0], pos[c][1],
                            color=col[c], lw=0)
        # Thin categories (built-up, environmental, coastal) overlap if
        # labelled at their own centre. Push them apart with leader lines.
        thin = left_tot[c] / total < 0.03
        for x, pos, ha, off in ((-0.02, lpos, "right", -0.09),
                                (1.065, rpos, "left", 0.09)):
            ymid = np.mean(pos[c])
            if thin:
                ax.annotate(t(c), xy=(0.045 if ha == "right" else 1.0, ymid),
                            xytext=(x + off, ymid + total * 0.045 * thin_off[c]),
                            ha=ha, va="center", fontsize=6.5, color="#333",
                            arrowprops=dict(arrowstyle="-", color=LIGHT, lw=0.6))
            else:
                ax.text(x, ymid, t(c), ha=ha, va="center", fontsize=7)

    lcur = {c: lpos[c][0] for c in cats}
    rcur = {c: rpos[c][0] for c in cats}
    for src in cats:
        for dst in cats:
            v = U.loc[src, dst]
            if v <= 0:
                continue
            y0a, y1a = lcur[src], lcur[src] + v
            y0b, y1b = rcur[dst], rcur[dst] + v
            # NB: do not name this `t` - it shadows the translation helper.
            u_ = np.linspace(0, 1, 60)
            sm = 3 * u_ ** 2 - 2 * u_ ** 3
            xs = 0.045 + u_ * (1.0 - 0.045)
            ax.fill_between(xs, y0a + (y0b - y0a) * sm, y1a + (y1b - y1a) * sm,
                            color=col[src], alpha=0.30 if src != dst else 0.13,
                            lw=0)
            lcur[src] = y1a; rcur[dst] = y1b
    ax.set_xlim(-0.20, 1.25); ax.set_ylim(-gap, max(ly, ry))
    ax.invert_yaxis(); ax.set_axis_off()
    ax.text(0.02, -gap * 2, "2000", fontsize=8, fontweight="bold")
    ax.text(1.0, -gap * 2, "2022", fontsize=8, fontweight="bold", ha="right")
    ax.set_title(t("Land-use flows, 2000 to 2022") + "\n" +
                 t("band width proportional to area; faint bands are land that did not change"),
                 loc="left", fontsize=8)
    save(fig, OUT / "S1_sankey_land_use_flows")


def S2_waterfall():
    """
    Stocks and flows on separate axes. A single zero-based axis makes the
    flows (6-16 bn) invisible against the stocks (127-140 bn), which is the
    opposite of what the figure is for.
    """
    f = ACC / "account3_national_constant.csv"
    if not f.exists():
        f = ACC / "account3_national_current.csv"
    if not need(f):
        return
    d = pd.read_csv(f, index_col=0)
    # national tables are in bn USD; older runs labelled the columns *_fcfa
    d = d.rename(columns=lambda c: c.replace("_usd_bn", "_fcfa"))
    per = [p.replace(" (partial)", "\n(partial)") for p in d.index]
    x = np.arange(len(d))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(DOUBLE_COL, 0.52 * DOUBLE_COL),
                                   sharex=True,
                                   gridspec_kw={"height_ratios": [1, 1.15]})

    ax1.plot(x, d.opening_fcfa, "o-", color="#8C8C8C", ms=4, label=t("Opening"))
    ax1.plot(x, d.closing_fcfa, "o-", color="#1A3D5C", ms=4, label=t("Closing"))
    ax1.fill_between(x, d.opening_fcfa, d.closing_fcfa, color="#1A3D5C", alpha=0.10)
    lo = min(d.opening_fcfa.min(), d.closing_fcfa.min())
    hi = max(d.opening_fcfa.max(), d.closing_fcfa.max())
    ax1.set_ylim(lo - (hi - lo) * 0.35, hi + (hi - lo) * 0.25)
    ax1.set_ylabel(t("Stock (bn USD)"))
    ax1.legend(ncol=2, loc="upper left"); ax1.grid(axis="y")
    panel_label(ax1, "a")
    ax1.set_title(t("Opening and closing stock — note the truncated axis"),
                  loc="left", fontsize=8)

    w = 0.26
    ax2.bar(x - w, d.additions_fcfa, w, color="#1E6B3A", label=t("Additions"))
    ax2.bar(x, -d.reductions_fcfa, w, color="#C4281B", label=t("Reductions"))
    if "revaluations_fcfa" in d.columns:
        ax2.bar(x + w, d.revaluations_fcfa, w, color="#3E7CA6",
                label=t("Revaluation"))
    ax2.axhline(0, color=GREY, lw=0.6)
    ax2.set_xticks(x); ax2.set_xticklabels(per, fontsize=7)
    ax2.set_ylabel(t("Flow (bn USD)"))
    ax2.legend(ncol=3, loc="upper left"); ax2.grid(axis="y")
    panel_label(ax2, "b")
    ax2.set_title(t("Flows within each period"), loc="left", fontsize=8)

    fig.suptitle(t("SEEA Core Account 3, national"), x=0.02, ha="left",
                 fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save(fig, OUT / "S2_account3_waterfall")


def S3_additions_reductions():
    f = ACC / "account1_landcover_adm0.csv"
    if not need(f):
        return
    a1 = pd.read_csv(f)
    # Order by total flux so the eye lands on the classes that move, and drop
    # classes with no pixels in Senegal.
    tot = (a1.groupby("category")[["additions_ha", "reductions_ha"]].sum()
           .sum(axis=1).sort_values())
    classes = [c for c in tot.index if tot[c] > 0 and not c.startswith("Snow")]

    fig, axes = plt.subplots(1, len(PERIODS),
                             figsize=(DOUBLE_COL, 0.46 * DOUBLE_COL),
                             sharey=True, sharex=True)
    for k, (ax, p) in enumerate(zip(axes, PERIODS)):
        d = a1[a1.period == p].set_index("category").reindex(classes).fillna(0)
        y = np.arange(len(d))
        ax.barh(y, d.additions_ha / 1000, color="#1E6B3A", height=0.64,
                label=t("Additions") if k == 0 else None)
        ax.barh(y, -d.reductions_ha / 1000, color="#C4281B", height=0.64,
                label=t("Reductions") if k == 0 else None)
        ax.axvline(0, color=GREY, lw=0.6)
        ax.set_yticks(y)
        if k == 0:
            # With sharey=True, set_yticklabels([]) on ANY panel clears the
            # shared axis. Label the first, hide the rest with tick_params.
            ax.set_yticklabels([cover_name(c) for c in classes], fontsize=6.5)
        else:
            ax.tick_params(labelleft=False)
        ax.set_title(p.replace(" (partial)", "\n(partial)"), fontsize=7.5)
        ax.grid(axis="x")
    axes[0].legend(loc="lower left", fontsize=6.5)
    axes[len(PERIODS) // 2].set_xlabel(
        t("Reductions") + "  \u2190  " + t("thousand ha") + "  \u2192  " + t("Additions"))
    fig.suptitle(t("Gross additions and reductions by land cover class") + "\n" +
                 t("shared scale; the 2020–2022 panel spans two years, the others five"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    save(fig, OUT / "S3_additions_reductions")


def S4_composition():
    f = ACC / "builtup_composition_effect_constant.csv"
    if not need(f):
        return
    d = pd.read_csv(f, index_col=0).iloc[:, 0]
    fig, ax = plt.subplots(figsize=(SINGLE_COL * 1.5, 0.42 * DOUBLE_COL))
    ax.bar(range(len(d)), d.values,
           color=["#C4281B" if v < 0 else "#1E6B3A" for v in d.values], width=0.6)
    ax.axhline(0, color=GREY, lw=0.6)
    ax.set_xticks(range(len(d)))
    ax.set_xticklabels([i.replace(" (partial)", "") for i in d.index],
                       rotation=45, ha="right")
    ax.set_ylabel(t("Composition effect (billion USD)"))
    ax.grid(axis="y")
    ax.set_title(t("Where built-up land expanded") + "\n" +
                 "negative = growth concentrated in lower-priced regions",
                 loc="left", fontsize=8)
    save(fig, OUT / "S4_builtup_composition")


def S5_price_vs_area():
    f = ACC / "account3_monetary_adm1.csv"
    if not need(f):
        return
    a3 = pd.read_csv(f)
    d = a3[(a3.period == LAST) & (a3.category == "Built-up & related")]
    fig, ax = plt.subplots(figsize=(SINGLE_COL * 1.7, 0.50 * DOUBLE_COL))
    ax.scatter(d.closing_ha / 1000, d.price_usd_ha / 1000,
               s=(d.closing_usd / d.closing_usd.max() * 260) + 18,
               c=[GRADE_COLORS.get(g, GREY) for g in d.price_evidence],
               edgecolor="white", lw=0.7, zorder=3)
    # Interpolated regions all sit at one price, so their labels collide.
    # Stack them vertically with leader lines instead of overplotting.
    ax.set_yscale("log")
    d = d.sort_values("closing_ha")
    interp = d[d.price_evidence == "I"]
    evid = d[d.price_evidence != "I"]
    for _, r in evid.iterrows():
        ax.annotate(r["name"], (r.closing_ha / 1000, r.price_usd_ha / 1000),
                    xytext=(6, 5), textcoords="offset points", fontsize=6.5)
    if len(interp):
        names = ", ".join(interp["name"].tolist())
        xm = interp.closing_ha.mean() / 1000
        ym = interp.price_usd_ha.iloc[0] / 1000
        ax.annotate(f"interpolated price ({len(interp)} régions):\n{names}",
                    xy=(xm, ym), xytext=(0.04, 0.30), textcoords="axes fraction",
                    fontsize=6, color=GREY, va="top",
                    arrowprops=dict(arrowstyle="->", color=GREY, lw=0.6,
                                    connectionstyle="arc3,rad=0.2"))
    ax.set_xlabel(t("Built-up area (thousand ha)"))
    ax.set_ylabel(t("Built-up land price (thousand USD/ha, log)"))
    ax.grid(True, which="both")
    handles = [Patch(facecolor=GRADE_COLORS[g], label=grade_label(g))
               for g in ("E", "I") if g in set(d.price_evidence)]
    ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, -0.16),
              ncol=2)
    ax.set_title(t("Regional built-up price against extent") + "\n" +
                 t("marker size = contribution to national land wealth"),
                 loc="left", fontsize=8)
    save(fig, OUT / "S5_price_vs_area")


def S6_heatmaps_by_period():
    """
    Small multiples with abbreviated class names. Full names are wider than
    each panel and overlap the neighbouring axes; ticks are drawn only on the
    left column and bottom row of occupied panels.
    """
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    pairs = [(2000, 2005), (2005, 2010), (2010, 2015), (2015, 2020), (2020, 2022)]
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return
    Ms = [(a, b, _transition_matrix(a, b)) for a, b in pairs]
    vmax = max(np.nanmax(np.where(np.eye(len(m), dtype=bool), np.nan, m.values))
               for _, _, m in Ms)

    ncol = 3
    nrow = int(np.ceil(len(Ms) / ncol))
    fig, axes = plt.subplots(nrow, ncol,
                             figsize=(DOUBLE_COL, 0.78 * DOUBLE_COL))
    axes = np.atleast_2d(axes)
    for k, (a, b, M) in enumerate(Ms):
        r, c = divmod(k, ncol)
        ax = axes[r, c]
        V = M.values.astype(float).copy()
        np.fill_diagonal(V, np.nan)
        im = ax.imshow(V, cmap="viridis", norm=LogNorm(vmin=1, vmax=vmax))
        ax.set_title(f"{a}\u2013{b}", fontsize=8)
        short_r = [cover_short(x) for x in M.index]
        short_c = [cover_short(x) for x in M.columns]
        ax.set_xticks(range(len(M.columns)))
        ax.set_yticks(range(len(M.index)))
        # Ticks only on the outer edge of the occupied grid.
        last_row = (k + ncol) >= len(Ms)
        if last_row:
            ax.set_xticklabels(short_c, rotation=90, fontsize=5.5)
            ax.set_xlabel("to", fontsize=6.5)
        else:
            ax.set_xticklabels([])
        if c == 0:
            ax.set_yticklabels(short_r, fontsize=5.5)
            ax.set_ylabel("from", fontsize=6.5)
        else:
            ax.set_yticklabels([])
        ax.tick_params(length=2, pad=1)
    for k in range(len(Ms), nrow * ncol):
        axes.ravel()[k].set_axis_off()

    # Colourbar in the vacant grid slot rather than stealing width from the maps.
    if len(Ms) < nrow * ncol:
        slot = axes.ravel()[len(Ms)]
        cax = slot.inset_axes([0.15, 0.25, 0.06, 0.55])
    else:
        cax = None
    cb = fig.colorbar(im, cax=cax, ax=None if cax else axes, shrink=0.6)
    cb.set_label(t("Area converted (ha, log)"), fontsize=7)
    cb.ax.tick_params(labelsize=6)

    fig.suptitle(t("Transitions by accounting period (diagonal masked)"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save(fig, OUT / "S6_transition_heatmaps_by_period")



# =====================================================================
def _read_decimated(year, width=2200):
    """
    Nearest-neighbour decimated read - adequate for display maps and ~250x
    cheaper than a full 30 m read.

    NOTE: with a SCALAR band index, rasterio.read() returns a 2-D array, so
    out_shape must be 2-D and the result must not be indexed. Passing a
    3-element out_shape and then taking [0] silently yields a single row.
    """
    import rasterio
    lut = np.zeros(256, dtype="uint8")
    for k, v in CLASS_MAP.items():
        lut[k] = v
    with rasterio.open(LULC / f"lulc_senegal_{year}_epsg32628.tif") as r:
        sc = width / r.width
        h, w = max(1, int(r.height * sc)), max(1, int(r.width * sc))
        a = r.read(1, out_shape=(h, w))
    if a.ndim != 2:
        raise ValueError(f"decimated read of {year} returned shape {a.shape}, "
                         "expected 2-D")
    return lut[a]


def F7_lulc_panel():
    """Six-panel land cover map on the SEEA aggregated classes."""
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return

    present = [1, 2, 5, 6, 7, 8, 9, 10, 11, 13, 14]
    cmap = ListedColormap([COVER_COLORS[AGG14_NAME[i]] for i in present])
    norm = BoundaryNorm(list(range(len(present) + 1)), cmap.N)
    remap = np.zeros(15, dtype="int16") - 1
    for j, i in enumerate(present):
        remap[i] = j

    ncol = 4 if len(PANEL_YEARS) > 6 else 3
    nrow = int(np.ceil(len(PANEL_YEARS) / ncol))
    fig, axes = plt.subplots(nrow, ncol,
                             figsize=(DOUBLE_COL, 0.36 * DOUBLE_COL * nrow))
    axes = np.atleast_1d(axes).ravel()
    for k in range(len(PANEL_YEARS), len(axes)):
        axes[k].set_axis_off()
    for ax, y in zip(axes, PANEL_YEARS):
        g = remap[_read_decimated(y)].astype(float)
        g[g < 0] = np.nan
        ax.imshow(g, cmap=cmap, norm=norm, interpolation="nearest")
        ax.set_title(str(y), fontsize=8.5, fontweight="bold", pad=6)
        ax.set_axis_off()
    handles = [Patch(facecolor=COVER_COLORS[AGG14_NAME[i]], label=cover_name(AGG14_NAME[i]))
               for i in present]
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=6.5,
               frameon=False, bbox_to_anchor=(0.5, -0.03))
    span = f"{PANEL_YEARS[0]}\u2013{PANEL_YEARS[-1]}"
    extra = ("\n" + t("Epochs before 2000 come from the five-yearly product, "
                      "which does not share a class set with the annual series.")
             if PANEL_YEARS[0] < 2000 else "")
    fig.suptitle(t("Land cover on the SEEA aggregated classification, {span}")
                 .replace("{span}", span) + extra,
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0.07, 1, 0.95], h_pad=2.6)
    save(fig, OUT / "F7_lulc_panel")


def F8_change_frequency():
    """
    How many of the five accounting intervals each pixel changed class in.

    This is a diagnostic for the gross-flux question. A pixel that changes
    once is plausibly a conversion; one that changes in four or five
    consecutive intervals is more likely a classification that will not hold
    steady. Spatially clustered change suggests a real frontier; diffuse
    salt-and-pepper suggests instability.
    """
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return

    layers = [_read_decimated(y) for y in YEARS]
    valid = np.ones_like(layers[0], dtype=bool)
    for L in layers:
        valid &= (L > 0)
    freq = np.zeros(layers[0].shape, dtype="uint8")
    for a, b in zip(layers[:-1], layers[1:]):
        freq += (a != b).astype("uint8")
    f = freq.astype(float); f[~valid] = np.nan

    # share of the mapped area in each frequency band
    tot = int(valid.sum())
    if tot == 0:
        raise ValueError("no valid pixels after masking - check the rasters")
    shares = [100 * ((freq == k) & valid).sum() / tot for k in range(6)]

    colors = ["#E8E8E8", "#C9DB6E", "#8FBF5A", "#3E7CA6", "#1A3D5C", "#C4281B"]
    cmap = ListedColormap(colors)
    norm = BoundaryNorm(list(range(7)), cmap.N)

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.46 * DOUBLE_COL),
                                  gridspec_kw={"width_ratios": [1.35, 1]})
    ax.imshow(f, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_axis_off(); panel_label(ax, "a", dx=0.0)
    handles = [Patch(facecolor=colors[k], edgecolor=GREY, linewidth=0.4,
                     label=f"{k} {t('interval') if k == 1 else t('intervals')}  ({pct(shares[k])})")
               for k in range(6)]
    ax.legend(handles=handles, loc="lower left", fontsize=6, frameon=False,
              title=t("Class changed in"), title_fontsize=6.5)

    ax2.bar(range(6), shares, color=colors, edgecolor=GREY, linewidth=0.5)
    for k, v in enumerate(shares):
        ax2.text(k, v + 1, num(v), ha="center", fontsize=6.5, color=GREY)
    ax2.set_xticks(range(6))
    ax2.set_xlabel(t("Intervals in which the pixel changed class"))
    ax2.set_ylabel(t("Share of mapped area (%)"))
    ax2.grid(axis="y"); panel_label(ax2, "b")
    ax2.set_ylim(0, max(shares) * 1.18)

    fig.suptitle(t("Where, and how often, mapped land cover changes"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save(fig, OUT / "F8_change_frequency")
    pd.Series(shares, index=range(6),
              name="pct_of_mapped_area").to_csv(OUT / "change_frequency_shares.csv")
    print(f"     stable across all six epochs: {shares[0]:.1f}% of mapped area")


def F9_builtup_expansion():
    """Built-up extent in 2000 and the increment added by each later epoch."""
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return

    layers = {y: (_read_decimated(y, width=2600) == 1) for y in YEARS}
    era = np.zeros(layers[YEARS[0]].shape, dtype="int16") - 1
    era[layers[2000]] = 0
    for k, y in enumerate(YEARS[1:], start=1):
        era[layers[y] & (era < 0)] = k
    e = era.astype(float); e[era < 0] = np.nan

    cols = ["#4A4A4A", "#F2C14E", "#E8873A", "#D9542B", "#B02418", "#7A0F0A"]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(list(range(7)), cmap.N)
    labs = [t("Already built-up in 2000")] + [f"First built-up by {y}" for y in YEARS[1:]]

    fig, ax = plt.subplots(figsize=(DOUBLE_COL * 0.78, DOUBLE_COL * 0.52))
    ax.imshow(e, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_axis_off()
    ax.legend(handles=[Patch(facecolor=cols[i], label=l) for i, l in enumerate(labs)],
              loc="lower left", fontsize=6.5, frameon=False)
    ax.set_title(t("Built-up land: extent in 2000 and subsequent expansion") + "\n" +
                 t("Displayed at reduced resolution; built-up land is 0.65% of the "
                   "territory and is exaggerated by rendering."),
                 loc="left", fontsize=8)
    save(fig, OUT / "F9_builtup_expansion")



def F10_landuse_panel():
    """
    Six-panel land USE map. Core Account 2 is a headline result with no map
    behind it otherwise; Figure 3 and Table 5 report land-use values without
    showing where those uses are.
    """
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return

    uses = [u for u in USE_ORDER]
    idx = {u: i for i, u in enumerate(uses)}
    remap = np.zeros(15, dtype="int16") - 1
    for agg, use in USE_MAP.items():
        remap[agg] = idx[use]
    cmap = ListedColormap([USE_COLORS[u] for u in uses])
    norm = BoundaryNorm(list(range(len(uses) + 1)), cmap.N)

    ncol = 4 if len(PANEL_YEARS) > 6 else 3
    nrow = int(np.ceil(len(PANEL_YEARS) / ncol))
    fig, axes = plt.subplots(nrow, ncol,
                             figsize=(DOUBLE_COL, 0.36 * DOUBLE_COL * nrow))
    axes = np.atleast_1d(axes).ravel()
    for k in range(len(PANEL_YEARS), len(axes)):
        axes[k].set_axis_off()
    for ax, y in zip(axes, PANEL_YEARS):
        g = remap[_read_decimated(y)].astype(float)
        g[g < 0] = np.nan
        ax.imshow(g, cmap=cmap, norm=norm, interpolation="nearest")
        ax.set_title(str(y), fontsize=8.5, fontweight="bold", pad=6)
        ax.set_axis_off()
    fig.legend(handles=[Patch(facecolor=USE_COLORS[u], label=use_name(u)) for u in uses],
               loc="lower center", ncol=4, fontsize=6.5, frameon=False,
               bbox_to_anchor=(0.5, -0.02))
    note = t("Grassland assigned to Agriculture") if GRASS_AS_AG \
           else t("Grassland assigned to Other")
    fig.suptitle(t("SEEA land use, {span}")
                 .replace("{span}",
                          f"{PANEL_YEARS[0]}\u2013{PANEL_YEARS[-1]}") + "\n" + note,
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0.06, 1, 0.93], h_pad=2.6)
    save(fig, OUT / "F10_landuse_panel")


def F11_landuse_change():
    """
    Land-use change 2000 to 2022: stable classes in muted tone, converted
    land coloured by the use it moved to.
    """
    try:
        import rasterio  # noqa
    except ImportError:
        print("  SKIP - rasterio unavailable"); return
    if not (LULC / "lulc_senegal_2000_epsg32628.tif").exists():
        print("  SKIP - LULC rasters missing"); return

    uses = [u for u in USE_ORDER]
    idx = {u: i for i, u in enumerate(uses)}
    remap = np.zeros(15, dtype="int16") - 1
    for agg, use in USE_MAP.items():
        remap[agg] = idx[use]
    a = remap[_read_decimated(2000, width=2600)]
    b = remap[_read_decimated(2022, width=2600)]
    ok = (a >= 0) & (b >= 0)
    changed = ok & (a != b)

    # 0 = unchanged; 1..n = converted TO use i
    img = np.full(a.shape, np.nan)
    img[ok & ~changed] = 0
    for u, i in idx.items():
        img[changed & (b == i)] = i + 1
    cols = ["#EDEDED"] + [USE_COLORS[u] for u in uses]
    cmap = ListedColormap(cols)
    norm = BoundaryNorm(list(range(len(cols) + 1)), cmap.N)

    if ok.sum() == 0:
        raise ValueError("no valid pixels after masking - check the rasters")
    share = 100 * changed.sum() / ok.sum()
    to_counts = {u: int((changed & (b == i)).sum()) for u, i in idx.items()}
    tot = max(1, sum(to_counts.values()))

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.46 * DOUBLE_COL),
                                  gridspec_kw={"width_ratios": [1.4, 1]})
    ax.imshow(img, cmap=cmap, norm=norm, interpolation="nearest")
    ax.set_axis_off(); panel_label(ax, "a", dx=0.0)
    ax.legend(handles=[Patch(facecolor="#EDEDED", label=t("Land use unchanged"))] +
                      [Patch(facecolor=USE_COLORS[u], label=f"{t('Converted to')} {use_name(u)}")
                       for u in uses if to_counts[u] > 0],
              loc="lower left", fontsize=6, frameon=False)

    lab = [u for u in uses if to_counts[u] > 0]
    val = [100 * to_counts[u] / tot for u in lab]
    ax2.barh(range(len(lab)), val, color=[USE_COLORS[u] for u in lab], height=0.6)
    ax2.set_yticks(range(len(lab))); ax2.set_yticklabels([use_name(l) for l in lab], fontsize=7)
    ax2.set_xlabel(t("Share of all converted land (%)"))
    ax2.grid(axis="x"); panel_label(ax2, "b")
    ax2.set_title(f"{pct(share)} " + t("of the mapped territory changed land use between 2000 and 2022"),
                  loc="left", fontsize=8)

    fig.suptitle(t("Land-use change, 2000 to 2022"), x=0.02, ha="left",
                 fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    save(fig, OUT / "F11_landuse_change")
    print(f"     {share:.1f}% of mapped area changed land use 2000-2022")


def S8_subnational_boxplots():
    """Distribution of departmental outcomes within each r\u00e9gion."""
    f2 = ACC / "account2_landuse_adm2.csv"
    f3 = ACC / "account3_monetary_adm2.csv"
    if not need(f2, f3):
        return
    a2 = pd.read_csv(f2); a3 = pd.read_csv(f3)
    d2 = a2[a2.period == LAST]; d3 = a3[a3.period == LAST]
    ha = d2.groupby(["adm1", "pcode"]).closing_ha.sum()
    val = d3.groupby(["adm1", "pcode"]).closing_usd.sum()
    bu = (d2[d2.category == "Built-up & related"]
          .groupby(["adm1", "pcode"]).closing_ha.sum())
    d = pd.DataFrame({"usd_ha": val / ha, "bu_pct": 100 * bu / ha}).reset_index()
    order = d.groupby("adm1").usd_ha.median().sort_values().index.tolist()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.46 * DOUBLE_COL))
    for ax, col, lab, logy in [
            (ax1, "usd_ha", "Land wealth (USD per ha, log)", True),
            (ax2, "bu_pct", "Built-up share of departmental area (%)", True)]:
        data = [d[d.adm1 == r][col].values for r in order]
        bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.62,
                        medianprops=dict(color="#1A3D5C", lw=1.2),
                        flierprops=dict(marker="o", ms=2.5, mfc="#C4281B",
                                        mec="none", alpha=0.8),
                        boxprops=dict(lw=0.6), whiskerprops=dict(lw=0.6),
                        capprops=dict(lw=0.6))
        for b in bp["boxes"]:
            b.set_facecolor("#A8C9E0"); b.set_alpha(0.75)
        ax.set_yticklabels(order, fontsize=7)
        if logy:
            ax.set_xscale("log")
        ax.set_xlabel(lab); ax.grid(axis="x")
    panel_label(ax1, "a"); panel_label(ax2, "b")
    fig.suptitle(t("Departmental variation within r\u00e9gions, 2022") + "\n" +
                 t("r\u00e9gions ordered by median departmental land wealth per hectare"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    save(fig, OUT / "S8_subnational_boxplots")


def S9_rate_distribution():
    """Annualised change rates by class, distribution across the five periods."""
    f = ACC / "account1_landcover_adm0.csv"
    if not need(f):
        return
    a1 = pd.read_csv(f)
    yrs = {"2000-2005": 5, "2005-2010": 5, "2010-2015": 5,
           "2015-2020": 5, LAST: 2}
    a1 = a1[a1.period.isin(yrs)].copy()
    a1["yrs"] = a1.period.map(yrs)
    a1["rate"] = 100 * (a1.closing_ha - a1.opening_ha) / a1.opening_ha / a1.yrs
    a1["gross"] = 100 * (a1.additions_ha + a1.reductions_ha) / a1.opening_ha / a1.yrs
    order = a1.groupby("category").gross.median().sort_values().index.tolist()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(DOUBLE_COL, 0.44 * DOUBLE_COL),
                                   sharey=True)
    for ax, col, lab in [(ax1, "rate", t("Net change (% of opening stock per year)")),
                         (ax2, "gross", t("Gross flux (% of opening stock per year)"))]:
        data = [a1[a1.category == c][col].values for c in order]
        bp = ax.boxplot(data, vert=False, patch_artist=True, widths=0.6,
                        medianprops=dict(color="#1A3D5C", lw=1.2),
                        flierprops=dict(marker="o", ms=2.5, mfc="#C4281B",
                                        mec="none"),
                        boxprops=dict(lw=0.6), whiskerprops=dict(lw=0.6),
                        capprops=dict(lw=0.6))
        for b, c in zip(bp["boxes"], order):
            b.set_facecolor(COVER_COLORS.get(c, "#A8C9E0")); b.set_alpha(0.75)
        ax.set_xlabel(lab); ax.grid(axis="x")
    ax1.axvline(0, color=GREY, lw=0.8)
    # sharey doubles the shared FixedLocator; set positions explicitly
    ax1.set_yticks(range(1, len(order) + 1))
    ax1.set_yticklabels([cover_name(o) for o in order], fontsize=7)
    panel_label(ax1, "a"); panel_label(ax2, "b")
    fig.suptitle(t("Net change against gross flux by class, across the five accounting periods") + "\n" +
                 t("each box is the distribution over periods; note the scale difference between panels"),
                 x=0.02, ha="left", fontsize=9, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.90])
    save(fig, OUT / "S9_rate_distribution")


# =====================================================================
FIGS = {"F1": F1_area_vs_value, "F2": F2_evidence_grade, "F3": F3_trajectories,
        "F4": F4_heatmap, "F5": F5_choropleth, "F6": F6_discontinuity,
        "F7": F7_lulc_panel, "F8": F8_change_frequency,
        "F9": F9_builtup_expansion, "F10": F10_landuse_panel,
        "F11": F11_landuse_change,
        "S1": S1_sankey, "S2": S2_waterfall, "S3": S3_additions_reductions,
        "S4": S4_composition, "S5": S5_price_vs_area,
        "S6": S6_heatmaps_by_period,
        "S8": S8_subnational_boxplots, "S9": S9_rate_distribution}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    apply_style()
    for k, fn in FIGS.items():
        if a.only and k not in a.only:
            continue
        print(f"{k}  {fn.__name__}")
        try:
            fn()
        except Exception as e:
            print(f"  FAILED: {type(e).__name__}: {e}")
    print(f"\n{len([k for k in FIGS])} figures attempted, language "
          f"'{LANG}' -> {OUT}")
