# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 2 step 4: regional reanalysis-minus-sounding series, tests and decision (prereg s6-s8).

Usage: 04_tests.py [params_dir] [out_json]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from scipy import stats

import s2lib as L

S1 = L.s1lib
OBS = {("cape", "narr"): "obs_sbcape", ("cape", "era5"): "obs_mucape", ("lcl", "narr"): "obs_lcl",
       ("lcl", "era5"): "obs_lcl", ("srh", "narr"): "obs_srh", ("srh", "era5"): "obs_srh"}
# Sign of a (reanalysis - obs) trend that pushes the STP factor toward the dipole (east up, west down).
FACTOR_SIGN = {"cape": 1, "lcl": -1, "srh": 1}
WANT = {"east": 1, "west": -1}
MIN_PAIRS = 120


def station_series(p: dict, var: str, src: str) -> tuple[np.ndarray, np.ndarray]:
    """Annual mean of matched (reanalysis - obs), NaN for station-years with < 120 pairs; plus pair counts."""
    if f"{src}_{var}" not in p or OBS[(var, src)] not in p:
        return np.full(len(L.YEARS), np.nan), np.zeros(len(L.YEARS), int)
    d = p[f"{src}_{var}"] - p[OBS[(var, src)]]
    yrs = p["dates"] // 10000
    m, n = np.full(len(L.YEARS), np.nan), np.zeros(len(L.YEARS), int)
    for i, y in enumerate(L.YEARS):
        sel = (yrs == y) & np.isfinite(d)
        n[i] = int(sel.sum())
        if n[i] >= MIN_PAIRS:
            m[i] = float(d[sel].mean())
    return m, n


def step_frac(t: float | None, years: np.ndarray) -> np.ndarray:
    return np.zeros(len(years)) if t is None else np.clip(years + 1 - t, 0.0, 1.0)


def regional(ids, params, meta, var, src, years_mask):
    an, rs, mv, cnt = [], [], [], []
    for sid in ids:
        m, n = station_series(params[sid], var, src)
        m = np.where(years_mask, m, np.nan)
        if np.all(np.isnan(m)):
            continue
        an.append(m - np.nanmean(m))
        sw = meta[sid]["rrs_switch"] if meta[sid]["rrs_switch"] is not None else 2007.0
        rs.append(np.where(np.isfinite(m), step_frac(sw, L.YEARS), np.nan))
        moves = meta[sid]["moves"]
        mv.append(np.where(np.isfinite(m), sum((step_frac(t, L.YEARS) for t in moves), np.zeros(len(L.YEARS))), np.nan))
        cnt.append(n)
    if not an:
        return None
    an, rs, mv = np.array(an), np.array(rs), np.array(mv)
    with np.errstate(all="ignore"):
        r = np.nanmean(an, axis=0), np.nanmean(rs, axis=0), np.nanmean(mv, axis=0)
    return {"series": r[0], "rrs": r[1], "moves": r[2], "n_stations": np.sum(np.isfinite(an), axis=0),
            "pairs": np.array(cnt).sum(axis=0), "n_used": len(an)}


def bic_models(y, t, rrs, moves) -> dict:
    n = len(y)
    st = (t >= L.BREAK).astype(float)
    tc = t - t.mean()
    base = {"constant": [], "step_2003": [st], "linear_trend": [tc], "step_plus_trend": [st, tc]}
    extra = [moves] if np.nanmax(np.abs(moves)) > 0 else []
    out = {}
    for name, cols in base.items():
        for rsname, rcols in (("", []), ("+rrs", [rrs])):
            x = np.column_stack([np.ones(n)] + cols + rcols + extra)
            b, *_ = np.linalg.lstsq(x, y, rcond=None)
            rss = float(((y - x @ b) ** 2).sum())
            out[name + rsname] = {"bic": float(n * np.log(rss / n) + x.shape[1] * np.log(n)), "k": int(x.shape[1]),
                                  "coef": [float(c) for c in b]}
    # Preferred: lowest BIC among models at least 2 below every simpler (fewer-parameter) model.
    ok = [m for m, v in out.items() if all(v["bic"] <= w["bic"] - 2 for w in out.values() if w["k"] < v["k"])]
    pref = min(ok, key=lambda m: out[m]["bic"]) if ok else "constant"
    return {"models": out, "preferred": pref, "moves_covariate": bool(extra)}


def step_boot(y, t) -> dict:
    after = t >= L.BREAK
    dl = float(y[after].mean() - y[~after].mean())
    e = y.copy()
    e[after] -= y[after].mean()
    e[~after] -= y[~after].mean()
    rng = np.random.default_rng(L.SEED)
    null = np.empty(L.N_BOOT)
    for k in range(L.N_BOOT):
        es = e[S1.cbb_index(len(y), 5, rng)]
        null[k] = es[after].mean() - es[~after].mean()
    return {"delta_2003": dl, "p_block_bootstrap": float((1 + np.sum(np.abs(null) >= abs(dl))) / (1 + L.N_BOOT))}


def tests(reg) -> dict:
    ok = np.isfinite(reg["series"])
    y, t = reg["series"][ok], L.YEARS[ok].astype(float)
    ts = stats.theilslopes(y, t, alpha=0.95)
    return {"years_used": int(ok.sum()), "series": {int(a): float(b) for a, b in zip(t, y)},
            "n_stations_per_year": {int(a): int(b) for a, b in zip(L.YEARS, reg["n_stations"])},
            "stations_used": reg["n_used"], "mk_hamed_rao": S1.mk_hamed_rao(y),
            "theil_sen": {"slope_per_year": float(ts[0]), "ci95": [float(ts[2]), float(ts[3])]},
            "pettitt": S1.pettitt(y, t.astype(int)), "step": step_boot(y, t),
            "bic": bic_models(y, t, reg["rrs"][ok], reg["moves"][ok])}


def main() -> int:
    pdir = Path(sys.argv[1]) if len(sys.argv) > 1 else L.INTERIM / "params"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else L.LOGS / "results.json"
    st = json.loads((L.LOGS / "stations.json").read_text())
    meta = {r["id"]: r for r in st["stations"]}
    sel = st["selected"]
    params = {sid: dict(np.load(pdir / f"{sid}.npz")) for s in sel for sid in sel[s]}
    full = np.ones(len(L.YEARS), bool)
    res = {"schema": "alleyforge.sprint2.igra_results", "prereg_sha256": (L.LOGS / "igra_preregistration.sha256").read_text().split()[0],
           "selected": sel, "primary": {}, "secondary_srh": {}, "sensitivity": {}}
    for var in ("cape", "lcl", "srh"):
        for side in ("west", "east"):
            for src in ("narr", "era5"):
                reg = regional(sel[side], params, meta, var, src, full)
                key = f"{var}_{side}_{src}"
                bucket = res["secondary_srh"] if var == "srh" else res["primary"]
                bucket[key] = tests(reg) if reg else {"status": "no data"}
                if reg and var != "srh":
                    early = regional(sel[side], params, meta, var, src, L.YEARS <= 2004)
                    stay = [s for s in sel[side] if not meta[s]["moves"]]
                    nomove = regional(stay, params, meta, var, src, full) if stay else None
                    res["sensitivity"][key] = {
                        "1980_2004": tests(early)["mk_hamed_rao"] | {"theil_sen": tests(early)["theil_sen"]} if early else None,
                        "no_relocated": (tests(nomove)["mk_hamed_rao"] | {"stations": len(stay)}) if nomove else None}
    prim = res["primary"]
    keys = [k for k in prim if "status" not in prim[k]]
    have8 = len(keys) == 8
    q = dict(zip(keys, S1.bh([prim[k]["mk_hamed_rao"]["p"] for k in keys]))) if have8 else {}
    for k in keys:
        prim[k]["bh_q"] = q.get(k)
    dec = {}
    for var in ("cape", "lcl"):
        for side in ("west", "east"):
            n, e = prim.get(f"{var}_{side}_narr", {}), prim.get(f"{var}_{side}_era5", {})
            if "mk_hamed_rao" not in n:
                dec[f"{var}_{side}"] = {"supported": None, "why": "no NARR data"}
                continue
            sign_ok = np.sign(n["theil_sen"]["slope_per_year"]) == FACTOR_SIGN[var] * WANT[side]
            p = n["mk_hamed_rao"]["p"]
            c1 = (bool(sign_ok) and q[f"{var}_{side}_narr"] <= 0.10) if have8 else (False if (p > 0.10 or not sign_ok) else None)
            c2 = (q[f"{var}_{side}_era5"] > 0.10) if have8 else None
            c3 = n["bic"]["preferred"] not in ("constant", "constant+rrs")
            vals = [c1, c2, c3]
            sup = False if False in vals else (True if all(v is True for v in vals) else None)
            dec[f"{var}_{side}"] = {"c1_narr_trend_q_and_sign": c1, "c2_era5_flat": c2, "c3_bic_not_constant": c3,
                                    "sign_matches_dipole": bool(sign_ok), "narr_p": p, "supported": sup}
    sides = {s: [dec[f"{v}_{s}"]["supported"] for v in ("cape", "lcl")] for s in ("west", "east")}
    can = {s: any(x is not False for x in v) for s, v in sides.items()}
    yes = {s: any(x is True for x in v) for s, v in sides.items()}
    if not any(can.values()):
        outcome = "NULL"
    elif all(v is not None for s in sides.values() for v in s):
        outcome = "POSITIVE" if all(yes.values()) else "PARTIAL" if any(yes.values()) else "NULL"
    else:
        outcome = "PENDING_ERA5" if not have8 else "UNDETERMINED"
    rev = []
    if have8:
        for var in ("cape", "lcl"):
            for side in ("west", "east"):
                if q[f"{var}_{side}_era5"] <= 0.10 and q[f"{var}_{side}_narr"] > 0.10:
                    rev.append(f"{var}_{side}")
    res["decision"] = {"per_variable_side": dec, "outcome": outcome, "reversed_flags": rev,
                       "bh_family_complete": have8,
                       "rule": "supported if NARR-obs trend q<=0.10 with dipole sign, ERA5-obs q>0.10, NARR BIC-preferred not constant; POSITIVE both sides, PARTIAL one, NULL none"}
    S1.dump(out, res)
    print(json.dumps(res["decision"], indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
