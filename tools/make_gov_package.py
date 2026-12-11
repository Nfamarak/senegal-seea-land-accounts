#!/usr/bin/env python
"""
Assemble the government delivery package.

Refuses to build if anything is stale. The checks below encode every value
that has been corrected during preparation, so a package that builds is a
package whose numbers match the documents.

    python make_gov_package.py                 # build
    python make_gov_package.py --check-only    # verify without zipping
"""

import sys
import json
import shutil
import zipfile
import hashlib
import argparse
import datetime as dt
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from paths import OUT_ROOT as OUT   # noqa: E402

CODE = Path(__file__).resolve().parents[1] / "scripts"
STAGE = OUT / "gov_package"
# Files an earlier version of the pipeline wrote but the current one does not;
# never ship them if they are still lying in an output folder.
STALE = {"national_monetary_comparison.csv"}

# ---------------------------------------------------------------------
# Everything the documents assert. If the data disagrees, the build stops.
# ---------------------------------------------------------------------
EXPECT = {
    "forestry_fcfa_ha": 1_411_625.0,       # CWON timber only (2,455 USD/ha); mangroves excluded
    "pixel_area_ha":    0.091249,
    "national_area_ha": 19_676_665,
    "closing_constant_bn": 142.27,         # final run (575 FCFA/USD, mangroves excluded)
    "closing_current_bn":  157.82,         # final run
    "opening_current_bn":   84.80,         # final run
    "deflator": {"2000": 66.17, "2005": 74.76, "2010": 88.62,
                 "2015": 95.73, "2020": 100.0, "2022": 110.93},
    "periods": 5,
    "levels":  4,
}
FX = 575.0


def fail(msg):
    print(f"  FAIL  {msg}")
    return False


def check_accounts(d: Path, mode: str) -> bool:
    ok = True
    if not d.exists():
        return fail(f"{d.name} does not exist \u2014 run the accounts first")
    cfg = json.loads((d / "run_config.json").read_text())

    if cfg.get("price_mode") != mode:
        ok = fail(f"{d.name}: price_mode is '{cfg.get('price_mode')}', expected '{mode}'")
    f = cfg.get("price_base_fcfa_ha", {}).get("Forestry")
    if f is None or abs(f - EXPECT["forestry_fcfa_ha"]) > 1:
        ok = fail(f"{d.name}: forestry unit value is {f}, expected "
                  f"{EXPECT['forestry_fcfa_ha']:,.0f} \u2014 this run predates the CWON correction")
    px = cfg.get("pixel_area_ha", 0)
    if abs(px - EXPECT["pixel_area_ha"]) > 1e-6:
        ok = fail(f"{d.name}: pixel area {px}, expected {EXPECT['pixel_area_ha']}")

    if mode == "current":
        got = cfg.get("gdp_deflator_2020_100") or {}
        got = {str(k): float(v) for k, v in got.items()}
        if got != EXPECT["deflator"]:
            ok = fail(f"{d.name}: GDP deflator does not match the verified WDI series.\n"
                      f"        found    {got}\n"
                      f"        expected {EXPECT['deflator']}\n"
                      f"        -> re-run: PRICE_MODE=current python seea_accounts_all_scales.py")

    nat = pd.read_csv(d / f"account3_national_{mode}.csv", index_col=0)
    nat = nat.rename(columns=lambda c: c.replace("_usd_bn", "_fcfa"))
    close = nat.closing_fcfa.iloc[-1]
    want = EXPECT[f"closing_{mode}_bn"]
    if abs(close - want) > 0.05:
        ok = fail(f"{d.name}: 2022 closing is {close:.2f} bn, documents state {want:.2f} bn")
    if mode == "current":
        op = nat.opening_fcfa.iloc[0]
        if abs(op - EXPECT["opening_current_bn"]) > 0.05:
            ok = fail(f"{d.name}: 2000 opening is {op:.2f} bn, documents state "
                      f"{EXPECT['opening_current_bn']:.2f} bn")

    # structural integrity, checked rather than assumed
    for lvl in range(EXPECT["levels"]):
        a2 = pd.read_csv(d / f"account2_landuse_adm{lvl}.csv")
        if a2.period.nunique() != EXPECT["periods"]:
            ok = fail(f"{d.name}: ADM{lvl} has {a2.period.nunique()} periods, expected {EXPECT['periods']}")
        r = (a2.opening_ha + a2.additions_ha - a2.reductions_ha - a2.closing_ha).abs()
        if (r > 0.011).any():
            ok = fail(f"{d.name}: ADM{lvl} accounting identity violated in {(r>0.011).sum()} rows")
        tot = a2.groupby("period").closing_ha.sum().round(0).unique()
        if len(tot) != 1 or abs(tot[0] - EXPECT["national_area_ha"]) > 1:
            ok = fail(f"{d.name}: ADM{lvl} area totals {tot}, expected {EXPECT['national_area_ha']:,}")
    if ok:
        print(f"  OK    {d.name}: {mode} prices, closing {close:.2f} bn, "
              f"{EXPECT['levels']} levels, identities hold")
    return ok


def check_figures(d: Path, label: str, n_expected=19) -> bool:
    if not d.exists():
        return fail(f"{label}: {d} does not exist")
    n = len(list(d.glob("*.png")))
    if n < n_expected:
        return fail(f"{label}: {n} PNG files, expected {n_expected} "
                    f"\u2014 run {'LANG_FIG=fr ' if 'fr' in label else ''}python figures.py")
    print(f"  OK    {label}: {n} figures")
    return True


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for blk in iter(lambda: fh.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()[:16]


# ---------------------------------------------------------------------
def main(check_only=False):
    print("=" * 70)
    print("SENEGAL LAND ACCOUNTS \u2014 government package")
    print("=" * 70)
    print("\nPRE-FLIGHT CHECKS")
    ok = True
    ok &= check_accounts(OUT / "seea_accounts_constant", "constant")
    ok &= check_accounts(OUT / "seea_accounts_current",  "current")
    ok &= check_figures(OUT / "figures",    "figures (English)")
    ok &= check_figures(OUT / "figures_fr", "figures (French)")

    if not ok:
        print("\nPACKAGE NOT BUILT. Fix the items above and re-run.")
        return 1
    print("\n  All checks passed.")
    if check_only:
        return 0

    # ---------------- stage ----------------
    if STAGE.exists():
        shutil.rmtree(STAGE)
    layout = {
        "01_comptes_accounts/prix_constants_constant_prices": OUT / "seea_accounts_constant",
        "01_comptes_accounts/prix_courants_current_prices":   OUT / "seea_accounts_current",
        "02_figures/english": OUT / "figures",
        "02_figures/francais": OUT / "figures_fr",
        "04_codes_code": CODE,
    }
    for dest, src in layout.items():
        t = STAGE / dest
        t.mkdir(parents=True, exist_ok=True)
        for f in sorted(src.iterdir()):
            # a shared output folder can hold the OTHER price mode's national
            # table from an earlier run; ship only files of this folder's mode
            other = {"seea_accounts_constant": "_current.",
                     "seea_accounts_current": "_constant."}.get(src.name)
            if f.name in STALE or (other and other in f.name):
                print(f"  skipped stale file {f}")
                continue
            if f.is_file() and f.suffix.lower() in {".csv", ".json", ".png", ".pdf",
                                                    ".py", ".sbatch", ".md"}:
                shutil.copy2(f, t / f.name)

    docs = STAGE / "03_documents"
    docs.mkdir(parents=True, exist_ok=True)
    print("\n  NOTE: copy the manuscript, technical report, decks, briefs and "
          "infographics\n        into 03_documents/ before sending.")

    # ---------------- manifest ----------------
    cfg_c = json.loads((OUT / "seea_accounts_constant" / "run_config.json").read_text())
    nat_k = pd.read_csv(OUT / "seea_accounts_constant" / "account3_national_constant.csv", index_col=0)
    nat_c = pd.read_csv(OUT / "seea_accounts_current"  / "account3_national_current.csv",  index_col=0)
    nat_k = nat_k.rename(columns=lambda c: c.replace("_usd_bn", "_fcfa"))
    nat_c = nat_c.rename(columns=lambda c: c.replace("_usd_bn", "_fcfa"))
    # share of nominal growth that is revaluation (price), computed, not typed
    price_share = (nat_c.revaluations_fcfa.sum()
                   / (nat_c.closing_fcfa.iloc[-1] - nat_c.opening_fcfa.iloc[0]))

    lines = [
        "# Comptes des terres du S\u00e9n\u00e9gal 2000\u20132022 \u2014 dossier de donn\u00e9es",
        "# Senegal Land Accounts 2000\u20132022 \u2014 data package",
        "",
        f"Constitu\u00e9 le / assembled {dt.date.today().isoformat()}",
        "Banque mondiale avec l'ANSD \u00b7 World Bank with ANSD",
        "",
        "## Contenu / Contents",
        "",
        "| Dossier / folder | Contenu / contents |",
        "|---|---|",
        "| `01_comptes_accounts/` | Comptes 1, 2 et 3 aux quatre niveaux administratifs, en prix constants et courants (CSV) |",
        "| `02_figures/` | 19 figures, versions anglaise et fran\u00e7aise (PNG + PDF) |",
        "| `03_documents/` | Article, rapport technique, pr\u00e9sentations, notes |",
        "| `04_codes_code/` | Code source Python et scripts SLURM |",
        "",
        "## Chiffres cl\u00e9s / headline figures",
        "",
        "| | |",
        "|---|---|",
        f"| Territoire comptabilis\u00e9 / area accounted | {EXPECT['national_area_ha']:,} ha |",
        f"| Superficie du pixel / pixel area | {cfg_c['pixel_area_ha']:.6f} ha |",
        f"| Patrimoine 2022, prix constants 2020 | {nat_k.closing_fcfa.iloc[-1]:.2f} Md USD |",
        f"| Patrimoine 2022, prix courants | {nat_c.closing_fcfa.iloc[-1]:.2f} Md USD |",
        f"| Patrimoine 2000, prix courants | {nat_c.opening_fcfa.iloc[0]:.2f} Md USD |",
        f"| Part de l'effet prix / price share of nominal growth | {100 * price_share:.0f} % |",
        "",
        "## Notes m\u00e9thodologiques / methodological notes",
        "",
        "- Comptes \u00e9tablis en FCFA, convertis une seule fois \u00e0 575 FCFA/USD (moyenne 2020).",
        "  Accounts compiled in FCFA, converted once at 575 FCFA/USD (2020 average).",
        "- D\u00e9flateur du PIB : Banque mondiale WDI `NY.GDP.DEFL.ZS.AD` (s\u00e9rie cha\u00een\u00e9e,",
        "  base nationale 2014 = 100), rebas\u00e9 \u00e0 2020 = 100 :",
        "  " + ", ".join(f"{k} {v}" for k, v in EXPECT["deflator"].items()),
        "- Valeur unitaire foresti\u00e8re issue de CWON 2024 (bois uniquement, mangroves exclues) et non",
        "  du prix des terres agricoles. Forestry unit value from CWON, not an",
        "  agricultural proxy.",
        "- Les superficies sont des comptages de pixels, sans intervalles de",
        "  confiance. Areas are pixel counts, without confidence intervals.",
        "",
        "## Empreintes / checksums (SHA-256, 16 car.)",
        "",
        "| Fichier / file | SHA-256 |",
        "|---|---|",
    ]
    for f in sorted(STAGE.rglob("*")):
        if f.is_file() and f.suffix.lower() in {".csv", ".json"}:
            lines.append(f"| `{f.relative_to(STAGE)}` | `{sha(f)}` |")
    (STAGE / "LISEZMOI_README.md").write_text("\n".join(lines), encoding="utf-8")

    # ---------------- zip ----------------
    stamp = dt.date.today().strftime("%Y%m%d")
    zp = OUT / f"Comptes_Terres_Senegal_2000_2022_{stamp}.zip"
    with zipfile.ZipFile(zp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(STAGE.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(STAGE))
    n = len(list(STAGE.rglob("*")))
    print(f"\n  {n} files staged -> {STAGE}")
    print(f"  archive {zp}  ({zp.stat().st_size/1e6:.1f} MB)")
    print("\n  Add the documents to 03_documents/ and re-run to include them.")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true")
    sys.exit(main(ap.parse_args().check_only))
