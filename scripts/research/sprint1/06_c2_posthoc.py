# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""C2 post-hoc follow-up: mean-anchored Theil-Sen forecast. See c2_posthoc_prereg.md. Original C2 NULL stands."""
from __future__ import annotations

import importlib
import sys

import numpy as np
from scipy.stats import theilslopes

import s1lib
from s1lib import N_BOOT, SEED, cbb_index, dump, pct_ci
from convective_evt.config import SPC_CSV
from convective_evt.grid import axis, west_east_masks
from convective_evt.spc import ef1_plus, load_spc

c2 = importlib.import_module("01_c2_reports")
FIT, OOS = c2.FIT, c2.OOS


def fit_mean_anchored(year_list, sm):
    fit = (year_list >= FIT[0]) & (year_list <= FIT[1])
    x = year_list[fit].astype(np.float64)
    y = sm[fit]
    _, nl, nn = y.shape
    b = np.zeros((nl, nn))
    for i in range(nl):
        for j in range(nn):
            if np.all(y[:, i, j] == 0):
                continue
            b[i, j] = theilslopes(y[:, i, j], x).slope
    clim = y.mean(axis=0)
    a = clim - b * x.mean()  # line passes through (mean t, mean y)
    return a, b, clim


def half(year_list, sm, a, b, clim, oy, mask, rng):
    e_tr, e_cl, obs, ftr, fcl = c2.score(year_list, sm, a, b, clim, oy, mask)
    ss = c2.ss_from(e_tr, e_cl)
    n = len(oy)
    boot = np.array([c2.ss_from(e_tr, e_cl, cbb_index(n, 3, rng)) for _ in range(N_BOOT)])
    ci = pct_ci(boot)
    return {"SS": ss, "ci95": ci, "half_passes_alone": bool(ss > 0 and ci[0] > 0),
            "mean_trend_minus_clim": float((ftr - fcl[None, :]).mean()),
            "mean_obs_minus_clim": float((obs - fcl[None, :]).mean())}


def main() -> int:
    out = s1lib.out_dir(sys.argv)
    recs = [r for r in load_spc(SPC_CSV) if FIT[0] <= r.year <= OOS[1]]
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    res = {"schema": "alleyforge.sprint1.c2_posthoc", "label": "POST-HOC FOLLOW-UP; original C2 NULL stands",
           "prereg_sha256": (s1lib.ROOT / "logs/research/sprint1/c2_posthoc_prereg.sha256").read_text().split()[0]}
    windows = {"2018_2025": list(range(2018, 2026)), "2018_2024": list(range(2018, 2025)),
               "2018_2025_no2024": [y for y in range(2018, 2026) if y != 2024]}
    for label, subset in (("ef1_plus", ef1_plus(recs)), ("all", recs)):
        year_list, sm = c2.grids(subset)
        a, b, clim = fit_mean_anchored(year_list, sm)
        rng = np.random.default_rng(SEED)
        res[label] = {w: {h: half(year_list, sm, a, b, clim, oy, m, rng) for h, m in (("west", west), ("east", east))}
                      for w, oy in windows.items()}
    p = res["ef1_plus"]["2018_2025"]
    w, e = p["west"], p["east"]
    pos = w["SS"] > 0 and e["SS"] > 0 and w["ci95"][0] > 0 and e["ci95"][0] > 0
    res["decision"] = {"rule": "EF1+ 2018-2025: SS_west>0 and SS_east>0 and both 95% lower bounds>0",
                       "outcome": "POSITIVE" if pos else "NULL", "SS_west": w["SS"], "ci_west": w["ci95"],
                       "SS_east": e["SS"], "ci_east": e["ci95"]}
    dump(out / "c2_posthoc_results.json", res)
    print(res["decision"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
