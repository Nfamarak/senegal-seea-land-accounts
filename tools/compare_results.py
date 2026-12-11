#!/usr/bin/env python
"""
Compare a new run of the accounts with the published tables in results/.

    python tools/compare_results.py OUTPUT_ROOT

OUTPUT_ROOT holds seea_accounts_constant/, seea_accounts_current/ and
seea_accounts_grass_other/ (as written by hpc/run_accounts.sbatch). Every
numeric column of every published CSV is compared; a run reproduces the paper
when all tables agree within the tolerance (default 0.5 ha or 0.01 bn USD on
national tables, and 1e-6 relative elsewhere).
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parents[1]
PUBLISHED = REPO / "results"
RUNS = {"constant": "seea_accounts_constant",
        "current": "seea_accounts_current",
        "grass_other": "seea_accounts_grass_other"}


def norm(df):
    # older runs labelled bn-USD columns *_fcfa in the national tables
    return df.rename(columns=lambda c: c.replace("_fcfa", "_usd_bn")
                     if c.endswith("_fcfa") and "usd" not in c else c)


def compare(pub_f, new_f, national):
    a = pd.read_csv(pub_f)
    b = pd.read_csv(new_f)
    if national:
        a, b = norm(a), norm(b)
    # identify rows by every text column (codes, names, classes, periods)
    keys = [c for c in a.columns if c in b.columns
            and not pd.api.types.is_numeric_dtype(a[c])]
    if not keys:
        keys = [a.columns[0]]
    a[keys] = a[keys].astype(str)
    b[keys] = b[keys].astype(str)
    m = a.merge(b, on=keys, how="outer", suffixes=("_pub", "_new"),
                indicator=True)
    if (m["_merge"] != "both").any():
        return f"rows differ ({(m['_merge'] != 'both').sum()} unmatched)"
    worst = []
    for c in a.columns:
        if c in keys or not pd.api.types.is_numeric_dtype(a[c]):
            continue
        if f"{c}_new" not in m:
            return f"column {c} missing in new run"
        x, y = m[f"{c}_pub"].astype(float), m[f"{c}_new"].astype(float)
        tol = 0.011 if national else np.maximum(0.5, 1e-6 * x.abs())
        bad = ((x - y).abs() > tol) & ~(x.isna() & y.isna())
        if bad.any():
            worst.append(f"{c}: {bad.sum()} rows, max diff "
                         f"{(x - y).abs()[bad].max():.4g}")
    return "; ".join(worst) or None


def main(out_root):
    out_root = Path(out_root)
    failures = 0
    for run, folder in RUNS.items():
        new_dir = out_root / folder
        print(f"\n== {run}  ({new_dir})")
        if not new_dir.exists():
            print("   MISSING run folder"); failures += 1; continue
        for pub_f in sorted((PUBLISHED / run).glob("*.csv")):
            new_f = new_dir / pub_f.name
            if not new_f.exists():
                print(f"   MISSING  {pub_f.name}"); failures += 1; continue
            national = pub_f.name.startswith(("account3_national",
                                              "value_by_evidence"))
            msg = compare(pub_f, new_f, national)
            print(f"   {'OK  ' if msg is None else 'DIFF'}  {pub_f.name}"
                  + ("" if msg is None else f"  -> {msg}"))
            failures += msg is not None
    print("\nREPRODUCED: every published table matches." if failures == 0
          else f"\n{failures} table(s) differ or are missing.")
    return 1 if failures else 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
