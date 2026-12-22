# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 2 step 3: per-sounding parameters with MetPy, observed and NARR (and ERA5) at matched 00 UTC times.

Observed: SBCAPE, SBLCL height, SRH 0-1 km (Bunkers right mover). NARR: stored surface CAPE,
LCL from 2 m T/Td, SRH 0-1 km from 10 m + pressure-level winds. Usage: 03_params.py [out_dir]

When 05_era5.py has written every year (and S2_SKIP_ERA5 is not 1), each station file also gets
obs_mucape (observed MUCAPE), era5_cape (stored ERA5 CAPE), era5_lcl and era5_srh, built the same
way as the NARR ones. Without ERA5 the output is exactly the NARR-only output.
"""
from __future__ import annotations

import json
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

import metpy.calc as mpcalc
import numpy as np
from metpy.units import units

import s2lib as L

warnings.filterwarnings("ignore")
RD, G = 287.04, 9.80665
# Set while the NARR pressure-level download is incomplete, so reruns see identical inputs.
SKIP_NARR_SRH = os.environ.get("S2_SKIP_NARR_SRH") == "1"
NARR_P = np.array([1000, 975, 950, 925, 900, 875, 850, 825, 800, 775, 750, 725, 700, 650, 600, 550, 500, 450, 400, 350],
                  dtype=np.float64)[: L.NARR_NLEV] * 100.0
# Set to run without ERA5 even when its files exist (output then equals the NARR-only output).
SKIP_ERA5 = os.environ.get("S2_SKIP_ERA5") == "1"
ERA5_POINTS = L.LOGS / "era5_points.json"
ERA5_NAMES = ("cape", "t2m", "d2m", "u10", "v10", "sp", "u", "v", "z")  # files written by 05_era5.py


def lcl_height(psfc, t_k, td_k):
    """MetPy LCL, then hypsometric height of the LCL above the surface (m)."""
    p_l, t_l = mpcalc.lcl(psfc * units.Pa, t_k * units.K, np.minimum(td_k, t_k) * units.K)
    p_l, t_l = p_l.m_as("Pa"), t_l.m_as("K")
    return RD / G * 0.5 * (t_k + t_l) * np.log(psfc / p_l)


def srh01(p_pa, z_agl, u, v):
    """Bunkers right-mover SRH over 0-1 km AGL (MetPy, Davies-Jones sign)."""
    o = np.argsort(z_agl)
    p_pa, z_agl, u, v = p_pa[o], z_agl[o], u[o], v[o]
    _, keep = np.unique(z_agl, return_index=True)
    p_pa, z_agl, u, v = p_pa[keep], z_agl[keep], u[keep], v[keep]
    if len(z_agl) < 4 or z_agl[0] > 100.0 or z_agl[-1] < 6000.0:
        return np.nan
    pu, zu = p_pa * units.Pa, z_agl * units.m
    uu, vv = u * units("m/s"), v * units("m/s")
    rm, _, _ = mpcalc.bunkers_storm_motion(pu, uu, vv, zu)
    _, _, tot = mpcalc.storm_relative_helicity(zu, uu, vv, depth=1000 * units.m, storm_u=rm[0], storm_v=rm[1])
    return float(tot.m_as("m^2/s^2"))


def obs_mucape(th: np.ndarray, tk: np.ndarray, td_sfc: float) -> float:
    """MetPy MUCAPE on the SBCAPE levels (th[0] is the surface). In the lowest 300 hPa, where the parcel
    is chosen, only levels with a real dewpoint are used (from DPD, else from RH); NaN if fewer than 2.
    Above that layer missing dewpoints get SBCAPE's fill (T - 30 K); they do not affect the parcel."""
    rh = th[:, L.RH]
    td = np.full(len(th), np.nan)
    has_rh = np.isfinite(rh) & (np.nan_to_num(rh) > 0)
    if has_rh.any():
        td[has_rh] = mpcalc.dewpoint_from_relative_humidity(tk[has_rh] * units.K, rh[has_rh] * units.percent).m_as("K")
    td = np.where(np.isfinite(th[:, L.DPD]), tk - th[:, L.DPD], td)
    td[0] = td_sfc
    layer = th[:, L.P] >= th[0, L.P] - 30000.0
    if int(np.sum(layer & np.isfinite(td))) < 2:
        return np.nan
    keep = ~layer | np.isfinite(td)
    td = np.minimum(np.where(np.isfinite(td), td, tk - 30.0), tk)
    cape, _ = mpcalc.most_unstable_cape_cin(th[keep, L.P] * units.Pa, tk[keep] * units.K, td[keep] * units.K)
    return float(cape.m_as("J/kg"))


def obs_one(lev: np.ndarray, mucape: bool = False) -> dict:
    """Observed surface state, SBCAPE (and MUCAPE if asked) and SRH01 for one sounding (NaN where the prereg drops it)."""
    out = {"psfc": np.nan, "t": np.nan, "td": np.nan, "sbcape": np.nan, "srh": np.nan, "mucape": np.nan}
    sfc = lev[lev[:, L.LT2] == 1]
    if len(sfc) == 0 or not np.isfinite(sfc[0, L.P]) or not np.isfinite(sfc[0, L.T]):
        return out
    psfc, zsfc = sfc[0, L.P], sfc[0, L.GPH]
    out["psfc"], out["t"] = psfc, sfc[0, L.T] + 273.15
    if np.isfinite(sfc[0, L.DPD]):
        out["td"] = out["t"] - sfc[0, L.DPD]
    elif np.isfinite(sfc[0, L.RH]) and sfc[0, L.RH] > 0:
        # pre-1990s US records carry RH, not dewpoint depression
        out["td"] = float(mpcalc.dewpoint_from_relative_humidity(out["t"] * units.K, sfc[0, L.RH] * units.percent).m_as("K"))
    th = lev[np.isfinite(lev[:, L.P]) & np.isfinite(lev[:, L.T]) & (lev[:, L.P] <= psfc)]
    th = th[np.argsort(-th[:, L.P])]
    _, k = np.unique(-th[:, L.P], return_index=True)
    th = th[k]
    tk = th[:, L.T] + 273.15
    z = np.concatenate([[0.0], np.cumsum(RD / G * 0.5 * (tk[1:] + tk[:-1]) * np.log(th[:-1, L.P] / th[1:, L.P]))])
    n3_t = int(np.sum(z <= 3000.0))
    if n3_t < 6 or th[0, L.P] != psfc:
        out["td"] = np.nan  # rule: fewer than 6 levels below 3 km -> drop CAPE and LCL
        return out
    if np.isfinite(out["td"]):
        top = th[:, L.P] >= 10000.0
        td = np.where(np.isfinite(th[:, L.DPD]), tk - th[:, L.DPD], tk - 30.0)
        td[0] = out["td"]
        try:
            cape, _ = mpcalc.surface_based_cape_cin(th[top, L.P] * units.Pa, tk[top] * units.K, td[top] * units.K)
            out["sbcape"] = float(cape.m_as("J/kg"))
        except Exception:  # noqa: BLE001
            pass
        if mucape:
            try:
                out["mucape"] = obs_mucape(th[top], tk[top], out["td"])
            except Exception:  # noqa: BLE001
                pass
    w = lev[np.isfinite(lev[:, L.WDIR]) & np.isfinite(lev[:, L.WSPD])]
    if len(w) and np.isfinite(zsfc):
        lnp = np.log(th[:, L.P])
        zw = np.where(np.isfinite(w[:, L.GPH]), w[:, L.GPH] - zsfc, np.interp(-np.log(np.where(np.isfinite(w[:, L.P]), w[:, L.P], np.nan)), -lnp, z))
        pw = np.where(np.isfinite(w[:, L.P]), w[:, L.P], np.exp(np.interp(zw, z, lnp)))
        ok = np.isfinite(zw) & np.isfinite(pw) & (zw >= 0)
        if int(np.sum(ok & (zw <= 3000.0))) >= 6:
            rad = np.radians(w[ok, L.WDIR])
            spd = w[ok, L.WSPD]
            try:
                out["srh"] = srh01(pw[ok], zw[ok], -spd * np.sin(rad), -spd * np.cos(rad))
            except Exception:  # noqa: BLE001
                pass
    return out


def narr_srh(u10, v10, u, v, h, hsfc):
    agl = h - hsfc
    ok = np.isfinite(agl) & np.isfinite(u) & np.isfinite(v) & (agl > 10.0)
    if ok.sum() < 4 or not (np.isfinite(u10) and np.isfinite(v10)):
        return np.nan
    z = np.concatenate([[10.0], agl[ok]])
    lnp = np.log(NARR_P[ok])
    p10 = np.exp(lnp[0] + (lnp[1] - lnp[0]) * (10.0 - agl[ok][0]) / (agl[ok][1] - agl[ok][0]))
    return srh01(np.concatenate([[p10], NARR_P[ok]]), z, np.concatenate([[u10], u[ok]]), np.concatenate([[v10], v[ok]]))


def era5_srh(u10, v10, sp, t2, u, v, h, hsfc, p_lev):
    """As narr_srh: 10 m wind at 10 m, then pressure levels more than 10 m above the grid surface and
    below the ERA5 surface pressure. The 10 m pressure is hypsometric from surface pressure and 2 m T."""
    agl = h - hsfc
    ok = np.isfinite(agl) & np.isfinite(u) & np.isfinite(v) & (agl > 10.0) & (p_lev < sp)
    if ok.sum() < 4 or not (np.isfinite(u10) and np.isfinite(v10) and np.isfinite(sp) and np.isfinite(t2)):
        return np.nan
    p10 = sp * np.exp(-G * 10.0 / (RD * t2))
    return srh01(np.concatenate([[p10], p_lev[ok]]), np.concatenate([[10.0], agl[ok]]),
                 np.concatenate([[u10], u[ok]]), np.concatenate([[v10], v[ok]]))


def era5_ready() -> bool:
    if SKIP_ERA5 or not ERA5_POINTS.exists():
        return False
    return all((L.ERA5 / f"{k}_{y}.npy").exists() for k in ERA5_NAMES for y in L.YEARS)


def era5_params(j: int, dates: np.ndarray, psfc: np.ndarray, ok: np.ndarray, e5: dict) -> dict:
    """ERA5 CAPE, LCL (observed psfc, ERA5 2 m T/Td, as narr_lcl) and SRH01 at the matched days."""
    s = {k: {y: np.load(L.ERA5 / f"{k}_{y}.npy", mmap_mode="r")[j] for y in L.YEARS} for k in ERA5_NAMES}
    p_lev = np.asarray(e5["levels_hpa"], dtype=np.float64) * 100.0
    n = len(dates)
    cape, t2, d2, srh = (np.full(n, np.nan) for _ in range(4))
    for i, d in enumerate(dates):
        y, m, dd = int(d // 10000), int(d // 100 % 100), int(d % 100)
        doy = date(y, m, dd).timetuple().tm_yday - 1
        cape[i], t2[i], d2[i] = float(s["cape"][y][doy]), float(s["t2m"][y][doy]), float(s["d2m"][y][doy])
        try:
            srh[i] = era5_srh(float(s["u10"][y][doy]), float(s["v10"][y][doy]), float(s["sp"][y][doy]), t2[i],
                              np.asarray(s["u"][y][doy], float), np.asarray(s["v"][y][doy], float),
                              np.asarray(s["z"][y][doy], float), e5["hsfc"], p_lev)
        except Exception:  # noqa: BLE001
            srh[i] = np.nan
    lcl = np.full(n, np.nan)
    ok2 = ok & np.isfinite(t2) & np.isfinite(d2)
    lcl[ok2] = lcl_height(psfc[ok2], t2[ok2], d2[ok2])
    return {"era5_cape": cape, "era5_lcl": lcl, "era5_srh": srh}


def station(args) -> dict:
    j, sid, hsfc, out, e5 = args  # e5: None, or the ERA5 grid surface height and levels for this station
    rec = np.load(L.INTERIM / "igra" / f"{sid}.npz")
    dates, off, lev = rec["dates"], rec["off"], rec["lev"]
    N = L.INTERIM / "narr"
    mono = {k: {y: np.load(N / f"{k}_{y}.npy", mmap_mode="r")[j] for y in L.YEARS}
            for k in ("cape", "air.2m", "dpt.2m", "uwnd.10m", "vwnd.10m")}
    pres_cache: dict = {}
    rows, mu = [], []
    for i, d in enumerate(dates):
        y, m, dd = int(d // 10000), int(d // 100 % 100), int(d % 100)
        doy = date(y, m, dd).timetuple().tm_yday - 1
        o = obs_one(lev[off[i]:off[i + 1]], mucape=e5 is not None)
        mu.append(o["mucape"])
        key = f"{y}{m:02d}"
        if key not in pres_cache:
            pres_cache.clear()
            files = [N / f"{k}_{key}.npy" for k in ("uwnd", "vwnd", "hgt")]
            pres_cache[key] = ({k: np.load(f, mmap_mode="r")[j] for k, f in zip(("uwnd", "vwnd", "hgt"), files)}
                               if all(f.exists() for f in files) else None)
        pc = pres_cache[key]
        try:
            if pc is None or SKIP_NARR_SRH:
                raise FileNotFoundError(key)
            ns = narr_srh(float(mono["uwnd.10m"][y][doy]), float(mono["vwnd.10m"][y][doy]),
                          np.asarray(pc["uwnd"][dd - 1], float), np.asarray(pc["vwnd"][dd - 1], float),
                          np.asarray(pc["hgt"][dd - 1], float), hsfc)
        except Exception:  # noqa: BLE001
            ns = np.nan
        rows.append([o["psfc"], o["t"], o["td"], o["sbcape"], o["srh"], float(mono["cape"][y][doy]),
                     float(mono["air.2m"][y][doy]), float(mono["dpt.2m"][y][doy]), ns])
    a = np.array(rows, dtype=np.float64)
    ok = np.isfinite(a[:, 0]) & np.isfinite(a[:, 1]) & np.isfinite(a[:, 2])
    obs_lcl = np.full(len(a), np.nan)
    narr_lcl = np.full(len(a), np.nan)
    obs_lcl[ok] = lcl_height(a[ok, 0], a[ok, 1], a[ok, 2])
    ok2 = ok & np.isfinite(a[:, 6]) & np.isfinite(a[:, 7])
    narr_lcl[ok2] = lcl_height(a[ok2, 0], a[ok2, 6], a[ok2, 7])
    res = {"dates": dates, "obs_sbcape": a[:, 3], "obs_lcl": obs_lcl, "obs_srh": a[:, 4],
           "narr_cape": a[:, 5], "narr_lcl": narr_lcl, "narr_srh": a[:, 8]}
    if e5 is not None:
        res["obs_mucape"] = np.array(mu, dtype=np.float64)
        res.update(era5_params(j, dates, a[:, 0], ok, e5))
    np.savez(Path(out) / f"{sid}.npz", **res)
    return {"id": sid, "n": int(len(dates)), **{k: int(np.isfinite(v).sum()) for k, v in res.items() if k != "dates"}}


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else L.INTERIM / "params"
    out.mkdir(parents=True, exist_ok=True)
    g = json.loads((L.LOGS / "narr_points.json").read_text())
    e5 = [None] * len(g["points"])
    if era5_ready():
        e = json.loads(ERA5_POINTS.read_text())
        if [p["id"] for p in e["points"]] != [p["id"] for p in g["points"]]:
            raise RuntimeError("era5_points.json and narr_points.json list different stations or orders")
        e5 = [{"hsfc": p["hgt_sfc"], "levels_hpa": e["levels_hpa"]} for p in e["points"]]
    print(f"ERA5: {'used' if e5[0] is not None else 'not used'}", file=sys.stderr)
    jobs = [(j, p["id"], p["hgt_sfc"], str(out), e5[j]) for j, p in enumerate(g["points"])]
    with ProcessPoolExecutor(14) as ex:
        counts = list(ex.map(station, jobs))
    L.s1lib.dump(out / "counts.json", counts)
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
