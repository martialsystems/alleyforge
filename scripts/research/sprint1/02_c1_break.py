# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""C1: step at 2003 in NARR-proxy minus ERA5 (CAPE, LCL factors), 1980-2017. Pre-registered.

NARR here is the Stage 0 proxy. NARR-true is not used (SRH sign defect, see 00_srh_sign_check.py).
"""
from __future__ import annotations

import sys

import numpy as np

import s1lib
from s1lib import N_BOOT, SEED, bh, cbb_index, dump, mk_hamed_rao, mk_tfpw, pct_ci, pettitt, snht
from convective_evt.grid import axis, west_east_masks
from convective_evt.stage_b.era5 import theil_sen_from_cube
from convective_evt.stage_b.era5_sign import load_narr_proxy_annual

Y0, Y1, BREAK = 1980, 2017, 2003
YEARS = np.arange(Y0, Y1 + 1)
TS = s1lib.ROOT / "outputs" / "stage_b" / "term_split"


def cube(src: str, term: str) -> np.ndarray:
    return np.stack([np.load(TS / f"{src}_{term}_{y}.npz")["annual"] for y in YEARS]).astype(np.float64)


def z(x: np.ndarray) -> np.ndarray:
    return (x - x.mean()) / x.std(ddof=1)


def delta(d: np.ndarray, brk: int) -> float:
    a = YEARS >= brk
    return float(d[a].mean() - d[~a].mean())


def step_test(d: np.ndarray, rng: np.random.Generator) -> dict:
    after = YEARS >= BREAK
    dl = delta(d, BREAK)
    e = d.copy()
    e[after] -= d[after].mean()
    e[~after] -= d[~after].mean()
    n = len(d)
    null = np.empty(N_BOOT)
    for k in range(N_BOOT):
        es = e[cbb_index(n, 4, rng)]
        null[k] = es[after].mean() - es[~after].mean()
    p = float((1 + np.sum(np.abs(null) >= abs(dl))) / (1 + N_BOOT))
    db, da = d[~after], d[after]
    ci = np.empty(N_BOOT)
    for k in range(N_BOOT):
        ci[k] = da[cbb_index(len(da), 4, rng)].mean() - db[cbb_index(len(db), 4, rng)].mean()
    placebo = {int(b): delta(d, int(b)) for b in range(1986, 2012)}
    others = [abs(v) for b, v in placebo.items() if b != BREAK]
    return {"delta_2003": dl, "p_block_bootstrap": p, "ci95": pct_ci(ci), "delta_2008": delta(d, 2008),
            "placebo_share_ge_2003": float(np.mean(np.array(others) >= abs(dl))),
            "placebo_max_year": int(max(placebo, key=lambda b: abs(placebo[b]))), "placebo": placebo,
            "pettitt": pettitt(d, YEARS), "snht": snht(d, YEARS),
            "mk_hamed_rao_full": mk_hamed_rao(d), "mk_tfpw_full": mk_tfpw(d),
            "mk_hamed_rao_before": mk_hamed_rao(d[~after]), "mk_hamed_rao_after": mk_hamed_rao(d[after])}


def bic_table(d: np.ndarray) -> dict:
    """Post-hoc (audit 9 Nov 2026), not pre-registered: OLS BIC of constant, step-2003, trend, step+trend."""
    n = len(d)
    st = (YEARS >= BREAK).astype(float)
    t = YEARS - YEARS.mean()
    out = {}
    for name, x in (("constant", np.c_[np.ones(n)]), ("step_2003", np.c_[np.ones(n), st]),
                    ("linear_trend", np.c_[np.ones(n), t]), ("step_plus_trend", np.c_[np.ones(n), st, t])):
        b, *_ = np.linalg.lstsq(x, d, rcond=None)
        rss = float(((d - x @ b) ** 2).sum())
        out[name] = float(n * np.log(rss / n) + x.shape[1] * np.log(n))
    out["lowest"] = min((k for k in out), key=lambda k: out[k])
    return out


def gate(years, c) -> dict:
    ts = theil_sen_from_cube(years, c)
    return {k: float(ts[k]) for k in ("west_mean_slope", "east_mean_slope", "east_minus_west")} | {"sign_pattern": bool(ts["sign_pattern"])}


def main() -> int:
    out = s1lib.out_dir(sys.argv)
    rng = np.random.default_rng(SEED)
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    res = {"schema": "alleyforge.sprint1.c1", "narr_source": "Stage 0 proxy (NARR hlcy 0-3 km, 10 m-500 hPa); NARR-true not used",
           "years": [Y0, Y1], "break": BREAK, "tests": {}, "series": {}}
    keys, pvals = [], []
    cubes = {}
    for term in ("cape", "lcl"):
        p, e = cube("proxy", term), cube("era5", term)
        assert np.isfinite(e).all() and np.isfinite(p).all(), term
        cubes[term] = (p, e)
        for bname, m in (("west", west), ("east", east)):
            xp = np.array([p[t][m].mean() for t in range(len(YEARS))])
            xe = np.array([e[t][m].mean() for t in range(len(YEARS))])
            d = z(xp) - z(xe)
            key = f"{term}_{bname}"
            res["series"][key] = {"proxy": xp, "era5": xe, "D": d}
            res["tests"][key] = step_test(d, rng)
            res["tests"][key]["mk_hamed_rao_proxy"] = mk_hamed_rao(xp)
            res["tests"][key]["mk_hamed_rao_era5"] = mk_hamed_rao(xe)
            res["tests"][key]["bic_posthoc"] = bic_table(d)
            keys.append(key); pvals.append(res["tests"][key]["p_block_bootstrap"])
    q = bh(pvals)
    for k, qq in zip(keys, q):
        res["tests"][k]["bh_q"] = qq
    passing = [k for k, pp, qq in zip(keys, pvals, q) if qq <= 0.10 and pp < 0.05]
    cond_a = bool(passing)

    stp = load_narr_proxy_annual()[1:]  # 1979-2017 -> 1980-2017
    before, after = YEARS < BREAK, YEARS >= BREAK
    b1_before = gate(YEARS[before], stp[before])
    b1_after = gate(YEARS[after], stp[after])
    b1 = (not b1_before["sign_pattern"]) and (not b1_after["sign_pattern"])
    b2 = {}
    for term in ("cape", "lcl"):
        p, e = cubes[term]
        sdp = p.std(axis=0, ddof=1); sde = e.std(axis=0, ddof=1)
        ok = (sdp > 0) & (sde > 0)
        zp = np.where(ok, (p - p.mean(axis=0)) / np.where(ok, sdp, 1), 0.0)
        ze = np.where(ok, (e - e.mean(axis=0)) / np.where(ok, sde, 1), 0.0)
        dc = zp - ze
        s = dc[after].mean(axis=0) - dc[before].mean(axis=0)
        adj = p - (s * sdp)[None] * after[:, None, None]
        g0, g1 = gate(YEARS, p), gate(YEARS, adj)
        b2[term] = {"unadjusted": g0, "adjusted": g1,
                    "reduction_of_east_minus_west": float(1.0 - g1["east_minus_west"] / g0["east_minus_west"]),
                    "mean_cell_step_west": float(s[west].mean()), "mean_cell_step_east": float(s[east].mean())}
    terms_passing = sorted({k.split("_")[0] for k in passing})
    b2_ok = bool(terms_passing) and all(b2[t]["reduction_of_east_minus_west"] >= 0.5 for t in terms_passing)
    cond_b = b1 and b2_ok
    outcome = "POSITIVE" if (cond_a and cond_b) else ("PARTIAL" if cond_a else "NULL")
    res["proxy_stp_epochs"] = {"1980_2002": b1_before, "2003_2017": b1_after, "full_1980_2017": gate(YEARS, stp)}
    res["step_adjustment"] = b2
    res["decision"] = {"condition_A_step_exists": cond_a, "tests_passing_A": passing,
                       "condition_B1_sign_gone_both_epochs": b1, "condition_B2_half_explained": b2_ok,
                       "condition_B": cond_b, "outcome": outcome,
                       "rule": "POSITIVE=A and B; PARTIAL=A not B; NULL=not A"}
    dump(out / "c1_results.json", res)
    print(res["decision"])
    for k in keys:
        t = res["tests"][k]
        print(k, round(t["delta_2003"], 3), round(t["p_block_bootstrap"], 4), round(t["bh_q"], 4))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
