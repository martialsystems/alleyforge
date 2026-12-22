# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 2 step 2: NARR 00 UTC values at the selected stations' nearest grid points, 1980-2017.

One OpenDAP request per file reads a box around all stations at 00 UTC only; the station
points are kept and the box is discarded. Resumable: finished pieces are skipped.
"""
from __future__ import annotations

import calendar
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import netCDF4
import numpy as np

import s2lib as L

MONO = {"cape": "cape", "air.2m": "air", "dpt.2m": "dpt", "uwnd.10m": "uwnd", "vwnd.10m": "vwnd"}
PRES = ("uwnd", "vwnd", "hgt")
OUT = L.INTERIM / "narr"


def grid() -> dict:
    sel = json.loads((L.LOGS / "stations.json").read_text())
    rows = {r["id"]: r for r in sel["stations"]}
    ids = sel["selected"]["west"] + sel["selected"]["east"]
    with netCDF4.Dataset(L.ROOT / "data" / "interim" / "narr" / "hgt.sfc.nc") as d:
        lat, lon, hgt = d["lat"][:], d["lon"][:], d["hgt"][0]
    pts = []
    for sid in ids:
        r = rows[sid]
        p1, p2 = np.radians(lat), np.radians(r["lat"])
        dl = np.radians(lon - r["lon"])
        dist = np.arccos(np.clip(np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl), -1, 1)) * 6371.0
        y, x = np.unravel_index(int(np.argmin(dist)), dist.shape)
        pts.append({"id": sid, "y": int(y), "x": int(x), "dist_km": float(dist[y, x]), "hgt_sfc": float(hgt[y, x])})
    ys, xs = [p["y"] for p in pts], [p["x"] for p in pts]
    return {"points": pts, "box": [min(ys), max(ys) + 1, min(xs), max(xs) + 1]}


def _read(url: str, var: str, box, nlev: int | None):
    y0, y1, x0, x1 = box
    for attempt in range(6):
        try:
            with netCDF4.Dataset(url) as d:
                v = d[var]
                a = v[0::8, 0:nlev, y0:y1, x0:x1] if nlev else v[0::8, y0:y1, x0:x1]
                return np.ma.filled(a.astype(np.float32), np.nan)
        except Exception as exc:  # noqa: BLE001
            print(f"retry {attempt + 1} {url}: {exc}", flush=True)
            time.sleep(min(2 ** attempt, 60))
    raise RuntimeError(url)


def job(args) -> str:
    kind, name, period, g = args
    dest = OUT / f"{name}_{period}.npy"
    if dest.exists():
        return "skip"
    y0, _, x0, _ = g["box"]
    if kind == "mono":
        a = _read(f"{L.NARR_MONO}/{name}.{period}.nc", MONO[name], g["box"], None)
        pts = np.stack([a[:, p["y"] - y0, p["x"] - x0] for p in g["points"]])
        ndays = 366 if calendar.isleap(int(period)) else 365
    else:
        a = _read(f"{L.NARR_PRES}/{name}.{period}.nc", name, g["box"], L.NARR_NLEV)
        pts = np.stack([a[:, :, p["y"] - y0, p["x"] - x0] for p in g["points"]])
        ndays = calendar.monthrange(int(period[:4]), int(period[4:]))[1]
    if pts.shape[1] != ndays:
        raise RuntimeError(f"{name} {period}: {pts.shape[1]} 00Z steps, expected {ndays}")
    tmp = dest.with_name(dest.stem + ".tmp.npy")
    np.save(tmp, pts)
    tmp.replace(dest)
    return "ok"


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    g = grid()
    L.s1lib.dump(L.LOGS / "narr_points.json", g)
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    jobs = []
    if which in ("all", "mono"):
        jobs += [("mono", n, str(y), g) for n in MONO for y in L.YEARS]
    if which in ("all", "pres"):
        jobs += [("pres", n, f"{y}{m:02d}", g) for y in L.YEARS for m in range(1, 13) for n in PRES]
    t0, done = time.time(), 0
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 3
    with ProcessPoolExecutor(workers) as ex:
        for r in ex.map(job, jobs):
            done += 1
            if done % 25 == 0 or done == len(jobs):
                print(f"{done}/{len(jobs)} {time.time() - t0:.0f}s last={r}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
