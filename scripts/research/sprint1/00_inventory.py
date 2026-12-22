# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 1 inventory: shapes, finite cells, means of every annual grid used."""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
TS = ROOT / "outputs/stage_b/term_split"
res = {}
def stat(paths, key="annual"):
    rows = []
    for p in paths:
        if not p.is_file():
            rows.append(None); continue
        a = np.load(p)[key]
        rows.append((int(np.isfinite(a).sum()), float(np.nanmean(a)) if np.isfinite(a).any() else None))
    return rows
yrs = range(1979, 2018)
for src in ("proxy", "era5"):
    for t in ("cape", "lcl", "srh", "bwd"):
        r = stat([TS / f"{src}_{t}_{y}.npz" for y in yrs])
        res[f"{src}_{t}"] = {"missing": [y for y, x in zip(yrs, r) if x is None],
                             "finite_min": min(x[0] for x in r if x), "finite_by_year_lt600": {y: x[0] for y, x in zip(yrs, r) if x and x[0] < 600},
                             "mean_1980_2017": float(np.mean([x[1] for y, x in zip(yrs, r) if x and y >= 1980]))}
for name, d, pat in (("proxy_stp", ROOT / "outputs/stage0/stp_annual", "stp_{}.npz"),
                     ("era5_stp", ROOT / "outputs/stage_b/era5_stp_annual", "era5_stp_{}.npz"),
                     ("narr_true_stp", ROOT / "outputs/stage_b/narr_true_stp_annual", "narr_true_stp_{}.npz")):
    r = stat([d / pat.format(y) for y in yrs])
    res[name] = {"missing": [y for y, x in zip(yrs, r) if x is None],
                 "finite_min": min(x[0] for x in r if x),
                 "mean_1980_2017": float(np.mean([x[1] for y, x in zip(yrs, r) if x and y >= 1980]))}
p = ROOT / "outputs/stage0/stp_annual/stp_1990.npz"
res["proxy_stp_keys"] = list(np.load(p).keys())
res["era5_factor_keys"] = list(np.load(TS / "era5_cape_1990.npz").keys())
res["other_files_narr_true_dir"] = sorted(x.name for x in (ROOT / "outputs/stage_b/narr_true_stp_annual").iterdir() if not x.name.startswith("narr_true_stp_19") and not x.name.startswith("narr_true_stp_20"))
print(json.dumps(res, indent=1))
