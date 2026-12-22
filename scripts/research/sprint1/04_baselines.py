# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 1 baselines that must reproduce. Reads repo outputs; writes only to the sprint1 folder."""
from __future__ import annotations

import sys

import numpy as np

import s1lib
from s1lib import dump
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5 import load_era5_cube, theil_sen_from_cube
from convective_evt.stage_b.era5_sign import _corr, load_narr_proxy_annual
from convective_evt.stage_b.term_split import summarize_source


def main() -> int:
    out = s1lib.out_dir(sys.argv)
    years = np.arange(1979, 2018)
    proxy = load_narr_proxy_annual()
    pts = theil_sen_from_cube(years, proxy)
    _, era5 = load_era5_cube(1979, 2017, StageBConfig().era5_annual_dir)
    ets = theil_sen_from_cube(years, era5)
    clim_r = _corr(np.nanmean(era5, axis=0), np.nanmean(proxy, axis=0))
    slope_r = _corr(ets["slopes"], pts["slopes"])
    ts = summarize_source(s1lib.ROOT / "outputs/stage_b/term_split", "proxy", 1979, 2017)["terms"]
    checks = {
        "proxy_west": (pts["west_mean_slope"], -0.1541394246078601, 1e-6),
        "proxy_east": (pts["east_mean_slope"], 0.43205251128597166, 1e-6),
        "era5_clim_r": (clim_r, 0.800513122819967, 1e-3),
        "era5_slope_r": (slope_r, 0.12773687934051953, 1e-3),
        "term_cape_west": (ts["cape"]["west_mean_slope"], -0.24756344702049896, 1e-6),
        "term_cape_east": (ts["cape"]["east_mean_slope"], 0.4903479303630849, 1e-6),
        "term_lcl_west": (ts["lcl"]["west_mean_slope"], -0.4253392426814244, 1e-6),
        "term_lcl_east": (ts["lcl"]["east_mean_slope"], 0.19604433075013408, 1e-6),
    }
    res = {k: {"got": float(g), "logged": e, "tol": t, "ok": bool(abs(g - e) <= t)} for k, (g, e, t) in checks.items()}
    res["all_ok"] = all(v["ok"] for v in res.values() if isinstance(v, dict))
    dump(out / "baselines.json", res)
    print("baselines all_ok:", res["all_ok"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
