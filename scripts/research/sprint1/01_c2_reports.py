# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""C2: does the 1979-2017 SPC report trend map beat climatology on 2018-2025? Pre-registered."""
from __future__ import annotations

import itertools
import sys

import numpy as np
from scipy.stats import theilslopes

import s1lib
from s1lib import N_BOOT, SEED, bh, cbb_index, dump, pct_ci
from convective_evt.config import SPC_CSV
from convective_evt.grid import annual_counts, axis, smooth_gaussian, west_east_masks
from convective_evt.spc import ef1_plus, load_spc
from convective_evt.theil_sen import meridian_means, slope_field

FIT = (1979, 2017)
OOS = (2018, 2025)
PERMS = np.array(list(itertools.permutations(range(8))), dtype=np.int64)


def grids(recs, days: bool = False):
    if days:
        seen = {}
        for r in recs:
            ci = (int(np.floor(r.lat - 28.0)), int(np.floor(r.lon + 110.0)))
            seen[(r.year, r.month, r.day, ci)] = r
        recs = list(seen.values())
    yrs = np.array([r.year for r in recs], dtype=np.int32)
    lat = np.array([r.lat for r in recs])
    lon = np.array([r.lon for r in recs])
    year_list, glons, glats, counts = annual_counts(yrs, lat, lon, FIT[0], OOS[1])
    return year_list, smooth_gaussian(counts)


def fit_forecasts(year_list, sm):
    fit = (year_list >= FIT[0]) & (year_list <= FIT[1])
    x = year_list[fit].astype(np.float64)
    y = sm[fit]
    _, nl, nn = y.shape
    a = np.zeros((nl, nn)); b = np.zeros((nl, nn))
    for i in range(nl):
        for j in range(nn):
            if np.all(y[:, i, j] == 0):
                continue
            r = theilslopes(y[:, i, j], x)
            a[i, j], b[i, j] = r.intercept, r.slope
    clim = y.mean(axis=0)
    return a, b, clim


def score(year_list, sm, a, b, clim, oos_years, mask):
    """Per-year SSE matrices for one region mask. E_tr[t_fore, s_obs], E_cl[s_obs]."""
    idx = [int(np.where(year_list == y)[0][0]) for y in oos_years]
    obs = np.stack([sm[k][mask] for k in idx])                       # (ny, ncell)
    ftr = np.stack([np.maximum(a + b * y, 0.0)[mask] for y in oos_years])
    fcl = clim[mask]
    e_tr = ((ftr[:, None, :] - obs[None, :, :]) ** 2).sum(axis=2)    # (ny, ny)
    e_cl = ((fcl[None, :] - obs) ** 2).sum(axis=1)
    return e_tr, e_cl, obs, ftr, fcl


def ss_from(e_tr, e_cl, sel=None):
    d = np.diag(e_tr)
    if sel is None:
        return float(1.0 - d.sum() / e_cl.sum())
    return float(1.0 - d[sel].sum() / e_cl[sel].sum())


def region_result(year_list, sm, a, b, clim, oos_years, mask, rng, do_perm):
    e_tr, e_cl, obs, ftr, fcl = score(year_list, sm, a, b, clim, oos_years, mask)
    ss = ss_from(e_tr, e_cl)
    n = len(oos_years)
    boot = np.array([ss_from(e_tr, e_cl, cbb_index(n, 3, rng)) for _ in range(N_BOOT)])
    out = {"SS": ss, "ci95": pct_ci(boot), "mse_trend": float(np.diag(e_tr).sum() / obs.size),
           "mse_clim": float(e_cl.sum() / obs.size),
           "mean_anom_obs_minus_clim": float((obs - fcl[None, :]).mean()),
           "mean_trend_minus_clim": float((ftr - fcl[None, :]).mean())}
    if do_perm and n == 8:
        tot = e_tr[np.arange(8)[None, :], PERMS].sum(axis=1)  # forecast t paired with obs perm[t]
        ss_perm = 1.0 - tot / e_cl.sum()
        out["perm_p"] = float(np.mean(ss_perm >= ss - 1e-12))
    return out


def cell_fdr(year_list, sm, a, b, clim, oos_years):
    idx = [int(np.where(year_list == y)[0][0]) for y in oos_years]
    obs = np.stack([sm[k] for k in idx]).reshape(8, -1)
    ftr = np.stack([np.maximum(a + b * y, 0.0) for y in oos_years]).reshape(8, -1)
    fcl = clim.reshape(-1)
    e_cl = ((fcl[None, :] - obs) ** 2).sum(axis=0)
    e = (ftr[:, None, :] - obs[None, :, :]) ** 2          # (t, s, cell)
    obs_tot = e[np.arange(8), np.arange(8)].sum(axis=0)
    ss = 1.0 - obs_tot / np.where(e_cl > 0, e_cl, np.nan)
    perm_tot = e[np.arange(8)[None, :], PERMS].sum(axis=1)  # (perm, cell)
    p = np.mean(perm_tot <= obs_tot[None, :] + 1e-12, axis=0)
    ok = np.isfinite(ss) & (e_cl > 0)
    q = np.full(p.shape, np.nan)
    q[ok] = bh(p[ok].tolist())
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    sig = ok & (q <= 0.10) & (ss > 0)
    return ({"n_cells_scored": int(ok.sum()), "n_cells_ss_pos": int(np.sum(ok & (ss > 0))),
             "n_cells_fdr10_ss_pos": int(sig.sum()),
             "n_west_fdr10": int(np.sum(sig & west.ravel())), "n_east_fdr10": int(np.sum(sig & east.ravel()))},
            ss.reshape(clim.shape), q.reshape(clim.shape))


def main() -> int:
    out = s1lib.out_dir(sys.argv)
    recs = [r for r in load_spc(SPC_CSV) if FIT[0] <= r.year <= OOS[1]]
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    lon2, lat2 = np.meshgrid(glons, glats)
    kansas = (lat2 >= 37.0) & (lat2 <= 40.0) & (lon2 >= -102.0) & (lon2 <= -94.6)
    res = {"schema": "alleyforge.sprint1.c2", "prereg_sha256": (s1lib.ROOT / "logs/research/sprint1/preregistration.sha256").read_text().split()[0],
           "statement_scope": "SPC report database, not tornado counts",
           "n_reports_by_year": {}, "baseline_report_slopes": {}}
    for y in range(OOS[0], OOS[1] + 1):
        res["n_reports_by_year"][str(y)] = {"all": sum(r.year == y for r in recs), "ef1_plus": sum(r.year == y and r.mag >= 1 for r in recs)}
    arrays = {}
    for label, subset, days in (("ef1_plus", ef1_plus(recs), False), ("all", recs, False), ("ef1_plus_days", ef1_plus(recs), True)):
        year_list, sm = grids(subset, days)
        a, b, clim = fit_forecasts(year_list, sm)
        rng = np.random.default_rng(SEED)
        if not days:
            fit = year_list <= FIT[1]
            slopes, _ = slope_field(year_list[fit], sm[fit])
            ref = np.load(s1lib.ROOT / f"outputs/stage0/report_slopes_{label}.npz")["slopes"]
            m = np.isfinite(ref) & np.isfinite(slopes)
            res["baseline_report_slopes"][label] = {
                "max_abs_diff": float(np.max(np.abs(ref[m] - slopes[m]))),
                "nan_pattern_equal": bool(np.array_equal(np.isfinite(ref), np.isfinite(slopes))),
                **meridian_means(slopes, west, east)}
        block = {}
        windows = {"2018_2025": list(range(2018, 2026)), "2018_2024": list(range(2018, 2025)),
                   "2018_2025_no2024": [y for y in range(2018, 2026) if y != 2024]}
        for wname, oy in windows.items():
            block[wname] = {}
            for rname, mask in (("west", west), ("east", east), ("kansas", kansas)):
                block[wname][rname] = region_result(year_list, sm, a, b, clim, oy, mask, rng, wname == "2018_2025")
        res[label] = block
        if label == "ef1_plus":
            res["ef1_plus_cell_map"], ss_map, q_map = cell_fdr(year_list, sm, a, b, clim, list(range(2018, 2026)))
            arrays.update(ss_map=ss_map, q_map=q_map, slope=b, clim=clim,
                          oos_mean=sm[year_list >= 2018].mean(axis=0), year_list=year_list,
                          west_series=np.array([sm[k][west].mean() for k in range(len(year_list))]),
                          east_series=np.array([sm[k][east].mean() for k in range(len(year_list))]),
                          west_trend=np.array([np.maximum(a + b * y, 0)[west].mean() for y in year_list]),
                          east_trend=np.array([np.maximum(a + b * y, 0)[east].mean() for y in year_list]),
                          west_clim=float(clim[west].mean()), east_clim=float(clim[east].mean()))
    p = res["ef1_plus"]["2018_2025"]
    w, e = p["west"], p["east"]
    positive = w["SS"] > 0 and e["SS"] > 0 and w["ci95"][0] > 0 and e["ci95"][0] > 0
    res["primary_decision"] = {"rule": "EF1+ 2018-2025: SS_west>0 and SS_east>0 and both 95% lower bounds>0",
                               "SS_west": w["SS"], "SS_east": e["SS"], "ci_west": w["ci95"], "ci_east": e["ci95"],
                               "outcome": "POSITIVE" if positive else "NULL"}
    res["oos_anomaly_sign_ef1"] = {"west": w["mean_anom_obs_minus_clim"], "east": e["mean_anom_obs_minus_clim"],
                                   "west_lt0_lt_east": bool(w["mean_anom_obs_minus_clim"] < 0 < e["mean_anom_obs_minus_clim"])}
    dump(out / "c2_results.json", res)
    np.savez(out / "c2_arrays.npz", **arrays)
    print(res["primary_decision"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
