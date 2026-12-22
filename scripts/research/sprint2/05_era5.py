# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 2 step 5: ERA5 00 UTC values at the selected stations' nearest 0.25-degree grid points, 1980-2017.

Per year, one Copernicus CDS request for single levels (raw file single_YYYY.nc) and twelve monthly
requests for pressure levels (raw files pres_YYYY_MM.nc; a yearly pressure-level request exceeds the CDS
cost limit), all over the stations' bounding box padded by 0.5 degrees (rounded outward to the
0.25-degree grid), 00 UTC only. The station points are saved as data/interim/sprint2/era5/{name}_{year}.npy,
shape (n_station, n_days) for single-level fields and (n_station, n_days, n_level) for pressure-level
fields, levels 1000 -> 350 hPa; the monthly pressure-level extracts are concatenated along time, so the
outputs are the same as from one yearly file (one 00 UTC step per day of the year, checked in order).
Geopotential is stored as height in metres (zsfc, z). The raw downloads are deleted once all outputs
of that year and kind are saved. Station order is stations.json "selected" west + east, the same as
narr_points.json.

Resumable and idempotent: a year/kind whose outputs all exist is skipped; a finished raw download
(yearly or monthly, written as .part, then renamed) is reused. Needs the cdsapi package and CDS
credentials (~/.cdsapirc, or CDSAPI_URL and CDSAPI_KEY); without them it exits with code 2 and does nothing.

Usage: 05_era5.py [--kind single|pres|all] [YEAR | FIRST-LAST ...]
  e.g. 05_era5.py 1980 1985   or   05_era5.py 1980-1985   or   05_era5.py --kind single 1980-2017
  --kind selects which kinds to process (default all: single, then pres, per year).
"""
from __future__ import annotations

import argparse
import calendar
import importlib.util
import json
import math
import os
import sys
import time
import zipfile
from datetime import date, timedelta
from pathlib import Path

import netCDF4
import numpy as np

import s2lib as L

G = 9.80665
RAW = L.ROOT / "data" / "raw" / "era5_points"
OUT = L.ERA5
POINTS = L.LOGS / "era5_points.json"
LEVELS = [1000, 975, 950, 925, 900, 875, 850, 825, 800, 775, 750, 700, 650, 600, 550, 500, 450, 400, 350]
# CDS request name -> (netCDF variable name, output name)
SINGLE = {"2m_temperature": ("t2m", "t2m"), "2m_dewpoint_temperature": ("d2m", "d2m"),
          "convective_available_potential_energy": ("cape", "cape"),
          "10m_u_component_of_wind": ("u10", "u10"), "10m_v_component_of_wind": ("v10", "v10"),
          "surface_pressure": ("sp", "sp"), "geopotential": ("z", "zsfc")}
PRES = {"u_component_of_wind": ("u", "u"), "v_component_of_wind": ("v", "v"), "geopotential": ("z", "z")}
KINDS = {"single": ("reanalysis-era5-single-levels", SINGLE), "pres": ("reanalysis-era5-pressure-levels", PRES)}


def credentials_problem() -> str | None:
    """None when cdsapi and credentials are present, else the reason. Never reads or prints the credentials."""
    if importlib.util.find_spec("cdsapi") is None:
        return "the cdsapi package is not installed (pip install cdsapi)"
    if not (Path.home() / ".cdsapirc").exists() and not (os.environ.get("CDSAPI_URL") and os.environ.get("CDSAPI_KEY")):
        return "no Copernicus CDS credentials found (~/.cdsapirc, or CDSAPI_URL and CDSAPI_KEY)"
    return None


def stations() -> list[dict]:
    sel = json.loads((L.LOGS / "stations.json").read_text())
    rows = {r["id"]: r for r in sel["stations"]}
    return [{"id": s, "lat": rows[s]["lat"], "lon": rows[s]["lon"]} for s in sel["selected"]["west"] + sel["selected"]["east"]]


def area(st: list[dict]) -> list[float]:
    """[N, W, S, E]: station bounding box padded by 0.5 degrees, rounded outward to the 0.25-degree grid."""
    lat, lon = [s["lat"] for s in st], [s["lon"] for s in st]
    return [math.ceil((max(lat) + 0.5) * 4) / 4, math.floor((min(lon) - 0.5) * 4) / 4,
            math.floor((min(lat) - 0.5) * 4) / 4, math.ceil((max(lon) + 0.5) * 4) / 4]


def request(kind: str, year: int, box: list[float], month: int | None = None) -> dict:
    """The whole year when month is None, else that one calendar month (its actual days only)."""
    if month is None:
        months, days = [f"{m:02d}" for m in range(1, 13)], [f"{d:02d}" for d in range(1, 32)]
    else:
        months = [f"{month:02d}"]
        days = [f"{d:02d}" for d in range(1, calendar.monthrange(year, month)[1] + 1)]
    r = {"product_type": ["reanalysis"], "variable": list(KINDS[kind][1]), "year": [str(year)],
         "month": months, "day": days,
         "time": ["00:00"], "area": box, "data_format": "netcdf", "download_format": "unarchived"}
    if kind == "pres":
        r["pressure_level"] = [str(p) for p in LEVELS]
    return r


def fetch(kind: str, req: dict, dest: Path) -> Path:
    """Retrieve req into dest (via .part, then rename) unless dest already exists."""
    if dest.exists():
        return dest
    import cdsapi  # checked by credentials_problem()

    part = dest.with_name(dest.name + ".part")
    cdsapi.Client().retrieve(KINDS[kind][0], req, str(part))
    part.replace(dest)
    return dest


def download(kind: str, year: int, box: list[float]) -> Path:
    return fetch(kind, request(kind, year, box), RAW / f"{kind}_{year}.nc")


def download_months(year: int, box: list[float]) -> list[Path]:
    """The twelve monthly pressure-level files of a year, in calendar order; months already present are reused."""
    return [fetch("pres", request("pres", year, box, m), RAW / f"pres_{year}_{m:02d}.nc") for m in range(1, 13)]


def open_all(path: Path) -> list:
    """The CDS may return a zip of several netCDF files instead of one file; open them all in memory."""
    if not zipfile.is_zipfile(path):
        return [netCDF4.Dataset(path)]
    with zipfile.ZipFile(path) as z:
        return [netCDF4.Dataset(n, memory=z.read(n)) for n in z.namelist() if n.endswith(".nc")]


def nearest(ds, st: list[dict]) -> list[dict]:
    """Nearest grid point to each station by great-circle distance."""
    lat = np.asarray(ds["latitude"][:], float)
    lon = (np.asarray(ds["longitude"][:], float) + 180.0) % 360.0 - 180.0
    glat, glon = np.meshgrid(lat, lon, indexing="ij")
    p1 = np.radians(glat)
    out = []
    for s in st:
        p2, dl = np.radians(s["lat"]), np.radians(glon - s["lon"])
        dist = np.arccos(np.clip(np.sin(p1) * np.sin(p2) + np.cos(p1) * np.cos(p2) * np.cos(dl), -1, 1)) * 6371.0
        y, x = np.unravel_index(int(np.argmin(dist)), dist.shape)
        out.append({"id": s["id"], "y": int(y), "x": int(x), "lat": float(lat[y]), "lon": float(lon[x]),
                    "dist_km": float(dist[y, x])})
    return out


def dates_00z(ds) -> tuple[str, list[int], list[date]]:
    """Time coordinate name, the indices of the 00 UTC steps and their dates, in file order."""
    name = "valid_time" if "valid_time" in ds.variables else "time"
    t = ds[name]
    when = netCDF4.num2date(t[:], t.units, getattr(t, "calendar", "standard"),
                            only_use_cftime_datetimes=False, only_use_python_datetimes=True)
    idx = [i for i, w in enumerate(when) if w.hour == 0 and w.minute == 0]
    return name, idx, [date(when[i].year, when[i].month, when[i].day) for i in idx]


def year_days(year: int) -> list[date]:
    return [date(year, 1, 1) + timedelta(k) for k in range(366 if calendar.isleap(year) else 365)]


def check_days(got: list[date], year: int) -> None:
    """Exactly one 00 UTC step per day of the year, in order."""
    want = year_days(year)
    if got != want:
        raise RuntimeError(f"ERA5 {year}: {len(got)} 00Z steps, expected {len(want)} (one per day, in order)")


def steps_00z(ds, year: int) -> tuple[str, list[int]]:
    """Time coordinate name and the indices of the 00 UTC steps; exactly one per day of the year, in order."""
    name, idx, got = dates_00z(ds)
    check_days(got, year)
    return name, idx


def station_values(ds, var: str, year: int, pts: list[dict]) -> np.ndarray:
    """(n_station, n_days[, n_level]) values of one variable at the station grid points."""
    tname, idx = steps_00z(ds, year)
    return extract(ds, var, year, tname, idx, pts)


def extract(ds, var: str, year: int, tname: str, idx: list[int], pts: list[dict]) -> np.ndarray:
    """(n_station, len(idx)[, n_level]) values of one variable at the time steps idx and the station grid points."""
    v = ds[var]
    dims = list(v.dimensions)
    lname = next((d for d in dims if d in ("pressure_level", "level")), None)
    if len(dims) != (4 if lname else 3):
        raise RuntimeError(f"ERA5 {year} {var}: unexpected dimensions {dims}")
    src = [dims.index(tname), dims.index("latitude"), dims.index("longitude")]
    blocks = []
    for k in range(0, len(idx), 32):  # a month or so at a time keeps memory small
        sl = [slice(None)] * len(dims)
        sl[src[0]] = idx[k:k + 32]
        a = np.ma.filled(np.ma.asarray(v[tuple(sl)]).astype(np.float64), np.nan)
        a = np.moveaxis(a, src, [0, -2, -1])  # (time, [level,] lat, lon)
        blocks.append(np.stack([a[..., p["y"], p["x"]] for p in pts]))
    out = np.concatenate(blocks, axis=1)
    if lname:
        have = [int(round(float(p))) for p in ds[lname][:]]
        out = out[..., [have.index(p) for p in LEVELS]]  # ValueError if a requested level is missing
    return out


def save(dest: Path, a: np.ndarray) -> None:
    tmp = dest.with_name(dest.stem + ".tmp.npy")
    np.save(tmp, a.astype(np.float32))
    tmp.replace(dest)


def check_points(pts: list[dict]) -> None:
    """Every year must use the same grid points as the ones recorded in era5_points.json."""
    if not POINTS.exists():
        return
    old = json.loads(POINTS.read_text())["points"]
    if [(p["id"], p["lat"], p["lon"]) for p in old] != [(p["id"], p["lat"], p["lon"]) for p in pts]:
        raise RuntimeError("ERA5 grid points differ from logs/research/sprint2/era5_points.json")


def pres_values(months: list[list], var: str, year: int, st: list[dict]) -> np.ndarray:
    """(n_station, n_days, n_level) values of one variable from the twelve monthly files, concatenated along
    time; the concatenated 00 UTC dates must be exactly one per day of the year, in order."""
    sets = [next(d for d in m if var in d.variables) for m in months]
    steps = [dates_00z(ds) for ds in sets]
    check_days([d for _, _, got in steps for d in got], year)
    parts, first = [], None
    for ds, (tname, idx, _) in zip(sets, steps):
        pts = nearest(ds, st)
        check_points(pts)
        if first is None:
            first = pts
        elif pts != first:
            raise RuntimeError(f"ERA5 {year} {var}: grid points differ between the monthly files")
        parts.append(extract(ds, var, year, tname, idx, pts))
    return np.concatenate(parts, axis=1)


def process_pres(year: int, st: list[dict], box: list[float]) -> str:
    """Pressure levels: twelve monthly downloads, combined into the same yearly outputs as one yearly file."""
    dests = {out: OUT / f"{out}_{year}.npy" for _, out in PRES.values()}
    if all(d.exists() for d in dests.values()):
        return "skip"
    raws = download_months(year, box)
    months: list[list] = []
    try:
        for r in raws:
            months.append(open_all(r))
        for nc, out in PRES.values():
            a = pres_values(months, nc, year, st)
            if nc == "z":
                a = a / G  # geopotential -> metres
            save(dests[out], a)
    finally:
        for sets in months:
            for d in sets:
                d.close()
    for r in raws:
        r.unlink()
    return "ok"


def process(kind: str, year: int, st: list[dict], box: list[float]) -> str:
    if kind == "pres":
        return process_pres(year, st, box)
    variables = KINDS[kind][1]
    dests = {out: OUT / f"{out}_{year}.npy" for _, out in variables.values()}
    if all(d.exists() for d in dests.values()):
        return "skip"
    raw = download(kind, year, box)
    sets = open_all(raw)
    try:
        for nc, out in variables.values():
            ds = next(d for d in sets if nc in d.variables)
            pts = nearest(ds, st)
            check_points(pts)
            a = station_values(ds, nc, year, pts)
            if nc == "z":
                a = a / G  # geopotential -> metres
            if out == "zsfc" and (year == L.Y0 or not POINTS.exists()):
                L.s1lib.dump(POINTS, {"source": "ERA5 0.25-degree grid point nearest each station (great circle)",
                                      "area_nwse": box, "levels_hpa": LEVELS, "hgt_source_year": year,
                                      "points": [{**p, "hgt_sfc": float(a[i, 0])} for i, p in enumerate(pts)]})
            save(dests[out], a)
    finally:
        for d in sets:
            d.close()
    raw.unlink()
    return "ok"


def years_from(args: list[str]) -> list[int]:
    if not args:
        return [int(y) for y in L.YEARS]
    out = set()
    for a in args:
        lo, _, hi = a.partition("-")
        out.update(range(int(lo), int(hi or lo) + 1))
    bad = sorted(y for y in out if not L.Y0 <= y <= L.Y1)
    if bad:
        raise SystemExit(f"years outside {L.Y0}-{L.Y1}: {bad}")
    return sorted(out)


def parse_args(argv: list[str]) -> tuple[list[str], list[str]]:
    """(kinds to process, in KINDS order; year arguments, unparsed)."""
    p = argparse.ArgumentParser(prog="05_era5.py", description="ERA5 00 UTC station values, sprint 2.")
    p.add_argument("--kind", choices=[*KINDS, "all"], default="all", help="which kinds to process (default all)")
    p.add_argument("years", nargs="*", metavar="YEAR | FIRST-LAST")
    a = p.parse_args(argv)
    return (list(KINDS) if a.kind == "all" else [a.kind]), a.years


def main() -> int:
    kinds, year_args = parse_args(sys.argv[1:])
    why = credentials_problem()
    if why:
        print(f"05_era5.py: {why}. Nothing was done.", file=sys.stderr)
        return 2
    years = years_from(year_args)
    RAW.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    st = stations()
    box = area(st)
    for y in years:
        for kind in kinds:
            t0 = time.time()
            r = process(kind, y, st, box)
            print(f"{y} {kind}: {r} {time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
