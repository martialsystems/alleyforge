# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""C4: annual-index swap attribution (plan T5), 1980-2017. Pre-registered. Descriptive."""
from __future__ import annotations

import sys

import numpy as np
from scipy.stats import theilslopes

import s1lib
from s1lib import SEED, cbb_index, dump, pct_ci
from convective_evt.grid import axis, smooth_gaussian, west_east_masks
from convective_evt.stage_b.era5 import theil_sen_from_cube
from convective_evt.stage_b.era5_sign import load_narr_proxy_annual
from convective_evt.stage_b.term_split import summarize_source

YEARS = np.arange(1980, 2018)
TERMS = ("cape", "lcl", "srh", "bwd")
TS = s1lib.ROOT / "outputs" / "stage_b" / "term_split"


def cube(src, term):
    return np.stack([np.load(TS / f"{src}_{term}_{y}.npz")["annual"] for y in YEARS]).astype(np.float64)


def norm(c):
    m = c.mean(axis=0)
    return np.where(m > 0, c / np.where(m > 0, m, 1.0), 0.0)


def summary(c, west, east, rng):
    ts = theil_sen_from_cube(YEARS, c)
    sm = smooth_gaussian(c)
    out = {k: float(ts[k]) for k in ("west_mean_slope", "east_mean_slope", "east_minus_west")}
    out["sign_pattern"] = bool(ts["sign_pattern"])
    for name, m in (("west", west), ("east", east)):
        s = np.array([sm[t][m].mean() for t in range(len(YEARS))])
        r = theilslopes(s, YEARS.astype(float))
        fit = r.intercept + r.slope * YEARS
        res = s - fit
        boots = np.array([theilslopes(fit + res[cbb_index(len(s), 4, rng)], YEARS.astype(float)).slope for _ in range(2000)])
        out[f"{name}_boxmean_slope"] = float(r.slope)
        out[f"{name}_boxmean_slope_ci95"] = pct_ci(boots)
    return out, ts["slopes"]


def main() -> int:
    out = s1lib.out_dir(sys.argv)
    rng = np.random.default_rng(SEED)
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    fp = {t: norm(cube("proxy", t)) for t in TERMS}
    fe = {t: norm(cube("era5", t)) for t in TERMS}
    p_proxy = np.prod([fp[t] for t in TERMS], axis=0)
    stp = load_narr_proxy_annual()[1:]
    ps, p_slopes = summary(p_proxy, west, east, rng)
    stp_ts = theil_sen_from_cube(YEARS, stp)
    m = np.isfinite(p_slopes) & np.isfinite(stp_ts["slopes"])
    r = float(np.corrcoef(p_slopes[m], stp_ts["slopes"][m])[0, 1])
    valid = bool(ps["sign_pattern"] and r >= 0.6)
    res = {"schema": "alleyforge.sprint1.c4", "years": [1980, 2017],
           "four_slot_T1": {"proxy": summarize_source(TS, "proxy", 1980, 2017)["terms"],
                            "era5": summarize_source(TS, "era5", 1980, 2017)["terms"],
                            "era5_srh_note": "INVALID: ERA5 srh built with sign-inverted srh_layer"},
           "validation": {"P_proxy": ps, "slope_map_r_vs_proxy_stp": r, "passes": valid,
                          "rule": "P_proxy west<0<east and r>=0.6"},
           "swaps": {}}
    if valid:
        for t in TERMS:
            sw = p_proxy * np.where(fp[t] > 0, fe[t] / np.where(fp[t] > 0, fp[t], 1.0), 0.0)
            s, _ = summary(sw, west, east, rng)
            red = 1.0 - s["east_minus_west"] / ps["east_minus_west"]
            s["reduction_of_east_minus_west"] = float(red)
            s["erases"] = bool((not s["sign_pattern"]) and red >= 0.5)
            s["status"] = "INVALID (SRH sign defect)" if t == "srh" else "valid"
            res["swaps"][t] = s
        res["erasing_factors_valid"] = [t for t in TERMS if t != "srh" and res["swaps"][t]["erases"]]
        res["outcome"] = "ATTRIBUTED" if res["erasing_factors_valid"] else "NO_SINGLE_VALID_FACTOR_ERASES"
    else:
        res["outcome"] = "UNAVAILABLE"
    dump(out / "c4_results.json", res)
    print(res["outcome"], res.get("erasing_factors_valid"), "r=", round(r, 3), ps["sign_pattern"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
