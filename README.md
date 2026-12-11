# Senegal SEEA land accounts, 2000–2022

Code and results for the paper

> Dampha, N.K., Diouf, I., Tall, A., Cham, D. *Small footprint, large value:
> land accounts for Senegal, 2000–2022, and the evidence basis of natural
> capital valuation.* Submitted to *Ecological Economics*.

The scripts compile the three land accounts of the System of
Environmental-Economic Accounting Central Framework (SEEA-CF) for Senegal at
four administrative levels (national, 14 régions, 46 départements,
arrondissements), from the GLC_FCS30D 30 m land-cover product:

| Account | Content |
|---|---|
| Account 1 | Physical land cover (14 aggregated classes): opening stock, additions, reductions, closing stock |
| Account 2 | Physical land use (agriculture, forestry, built-up, environmental functions, other, inland waters) |
| Account 3 | Monetary land use, in constant 2020 prices and in current prices, with every unit value graded by its evidence basis |

## Repository contents

```
scripts/
  paths.py                         data locations and the common reference grid
  fetch_glc_fcs30d_senegal.py      download GLC_FCS30D tiles from Zenodo and build the yearly rasters
  clip_glc_senegal_common_grid.py  alternative: clip global GLC_FCS30D mosaics onto the same grid
  seea_accounts_all_scales.py      Accounts 1-3 at ADM0-ADM3
  figures.py, figstyle.py          figures (English, or French with LANG_FIG=fr)
tools/
  print_reference_grid.py          write config/reference_grid.json from the original 2022 raster
  compare_results.py               compares a new run with the published tables in results/
  make_gov_package.py              checks the outputs and assembles the bilingual data package
hpc/run_accounts.sbatch            SLURM job that runs all three account versions and the figures
config/reference_grid.json         definition of the common 30 m grid
docs/LAND_VALUES.md                every unit value, its source, conversion and evidence grade
results/                           the account tables reported in the paper (see below)
environment.yml                    conda environment
```

## Input data (not included; all public)

| Input | Source | Place under |
|---|---|---|
| GLC_FCS30D land cover, 2000–2022 | Liu, Zhang and Zhao (2023), Zenodo, [doi:10.5281/zenodo.8239305](https://doi.org/10.5281/zenodo.8239305), CC BY 4.0; method in Zhang et al. (2024), *ESSD* 16, 1353–1381 | downloaded by `fetch_glc_fcs30d_senegal.py` |
| Administrative boundaries ADM0–ADM3 | OCHA Common Operational Datasets, ANAT release of 20 May 2024: <https://data.humdata.org/dataset/cod-ab-sen> | `data/boundaries/` (files `sen_admbnda_adm{0-3}_anat_20240520.shp`) |

Unit values come from published sources listed in `docs/LAND_VALUES.md`; they
are written into `seea_accounts_all_scales.py` and need no download.

## Setup

```bash
conda env create -f environment.yml
conda activate senegal-seea
```

By default all data live under `data/` in the repository. To use another
location, set environment variables (see `scripts/paths.py`):

```bash
export SEEA_BASE=/path/to/data        # root; contains lulc/, boundaries/, outputs/
# optional, if your folders are laid out differently:
export LULC_DIR=... BOUND_DIR=... SEEA_OUT=...
```

### Reference grid

Every year is written onto one grid (EPSG:32628, pixel area 0.0912489 ha) so
that hectares are comparable across years. `config/reference_grid.json`
defines it. If it is empty, fill it once from the original 2022 raster:

```bash
python tools/print_reference_grid.py /path/to/lulc_senegal_2022_epsg32628.tif
```

## Running

```bash
# 1. land-cover rasters (needs network)
python scripts/fetch_glc_fcs30d_senegal.py --download
python scripts/fetch_glc_fcs30d_senegal.py --build --years 2000 2005 2010 2015 2020 2022

# 2. accounts: the three versions used in the paper
SEEA_ACCOUNTS_DIR=data/outputs/seea_accounts_constant    PRICE_MODE=constant GRASS_AS_AG=1 python scripts/seea_accounts_all_scales.py
SEEA_ACCOUNTS_DIR=data/outputs/seea_accounts_current     PRICE_MODE=current  GRASS_AS_AG=1 python scripts/seea_accounts_all_scales.py
SEEA_ACCOUNTS_DIR=data/outputs/seea_accounts_grass_other PRICE_MODE=constant GRASS_AS_AG=0 python scripts/seea_accounts_all_scales.py

# 3. figures (FIG_TITLES=0 omits titles, as in the journal versions)
FIG_TITLES=0 python scripts/figures.py
```

On a SLURM cluster, `mkdir -p logs && sbatch hpc/run_accounts.sbatch` runs
steps 2 and 3 and then checks the new tables against `results/`.

To check any run by hand:

```bash
python tools/compare_results.py data/outputs     # prints REPRODUCED when every table matches
```

Settings read from the environment:

| Variable | Default | Meaning |
|---|---|---|
| `PRICE_MODE` | `constant` | `constant` (2020 prices) or `current` (revalued with the GDP deflator) |
| `GRASS_AS_AG` | `1` | `1`: grassland counted as agriculture; `0`: as "other" (sensitivity, Section 4.4) |
| `FX_FCFA_PER_USD` | `575` | exchange rate for the single FCFA to USD conversion (2020 average) |
| `DISCOUNT_RATE` | `0.04` | capitalisation rate for the environmental-functions value |
| `SEEA_ACCOUNTS_DIR` | `$SEEA_OUT/seea_accounts` | output folder of one run; use one folder per run |

The 30 m national rasters need about 64 GB of memory.

## Results (`results/`)

The tables reported in the paper, from the final run:

| Folder | Run |
|---|---|
| `constant/` | headline account, constant 2020 prices |
| `current/` | current prices (revaluation proxied by the GDP deflator) |
| `grass_other/` | sensitivity: grassland valued as "other" land |

Each holds `account1_landcover_adm{0-3}.csv`, `account2_landuse_adm{0-3}.csv`,
`account3_monetary_adm{0-3}.csv`, the national Account 3
(`account3_national_<mode>.csv`, in billion USD), the 2022 value by evidence
grade (`value_by_evidence_grade.csv`, billion USD), ADM0/ADM1 reconciliation,
and `run_config.json` with every parameter of the run. Areas are in hectares;
monetary columns ending in `_fcfa` are FCFA and those ending in `_usd` are USD;
national tables are in billion USD (`_usd_bn`).

Headline values (2022, constant 2020 prices): land wealth 142.27 billion USD;
built-up land 38.4% of land wealth on 0.65% of the territory; evidence grades
A 42.4%, E/I 38.4%, B 19.2%.

## Figures in the paper

| Paper | Script output |
|---|---|
| Figure 1 | `F7_lulc_panel` |
| Figure 2 | `F3_land_use_trajectories` |
| Figure 5 | `F4_transition_heatmap` |
| Figure 7 | `F1_area_vs_value_share` |
| Figure 8 | `F5_subnational_choropleth` |
| Figure 10 | `F2_evidence_grade` |
| Figures S1–S13 | `F10`, `F8`, `F11`, `F9`, `S6`, `S1`, `S3`, `S9`, `S2`, `S8`, `S5`, `S4`, `F6` (in that order) |

Figures 3, 4, 6, 9 and 11 of the paper were produced by a companion
implementation of the same accounts (I. Diouf, SenLand-SEEA) on GADM
boundaries; they are not generated by this repository.

`F6_class_discontinuity` needs `class_area_ha_by_year.csv`, which
`clip_glc_senegal_common_grid.py` writes.

## Limitations

All areas are pixel counts from GLC_FCS30D without design-based accuracy
adjustment or confidence intervals. The accuracy assessment proposed in the
paper (Table S1) has not been carried out. See Section 4.4 of the paper.

## Licence

Code: MIT (see `LICENSE`). Results in `results/`: CC BY 4.0. GLC_FCS30D is
distributed under CC BY 4.0 by its authors.

## Citation

See `CITATION.cff`. Please cite the paper and the archived release of this
repository (Zenodo DOI).
