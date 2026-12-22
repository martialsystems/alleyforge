# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Shared code for the sprint 2 IGRA radiosonde test (logs/research/sprint2/igra_preregistration.md)."""
from __future__ import annotations

import io
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "sprint1"))
import s1lib  # noqa: E402  (shared MK / Pettitt / BH / bootstrap code, fixed in sprint 1)

ROOT = s1lib.ROOT
RAW = ROOT / "data" / "raw" / "igra"
INTERIM = ROOT / "data" / "interim" / "sprint2"
ERA5 = INTERIM / "era5"  # station-point arrays written by 05_era5.py
LOGS = ROOT / "logs" / "research" / "sprint2"
Y0, Y1 = 1980, 2017
YEARS = np.arange(Y0, Y1 + 1)
BREAK = 2003
SEED = 20261109
N_BOOT = 10_000
LAT0, LAT1, LON0, LON1, SPLIT = 28.0, 48.0, -110.0, -80.0, -95.0
IGRA_URL = "https://www.ncei.noaa.gov/data/integrated-global-radiosonde-archive/access/data-por/{sid}-data.txt.zip"
NARR_MONO = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/monolevel"
NARR_PRES = "https://psl.noaa.gov/thredds/dodsC/Datasets/NARR/pressure"
NARR_NLEV = 20  # 1000 ... 350 hPa: reaches 6 km AGL at the highest stations, for the Bunkers motion


def side(lon: float) -> str:
    return "west" if lon < SPLIT else "east"


def station_list() -> list[dict]:
    out = []
    for line in (RAW / "igra2-station-list.txt").read_text().splitlines():
        if not line[12:20].strip() or not line[21:30].strip():
            continue
        out.append({"id": line[0:11], "lat": float(line[12:20]), "lon": float(line[21:30]),
                    "elev": float(line[31:37]), "state": line[38:40].strip(), "name": line[41:71].strip(),
                    "first": int(line[72:76]), "last": int(line[77:81])})
    return out


def prescreen() -> list[dict]:
    """Stations in the domain whose record can satisfy 34 of 38 years (first <= 1984, last >= 2013)."""
    return [s for s in station_list() if LAT0 <= s["lat"] <= LAT1 and LON0 <= s["lon"] <= LON1
            and s["first"] <= Y0 + 4 and s["last"] >= Y1 - 4]


def _num(s: str, scale: float = 1.0) -> float:
    v = int(s) if s.strip() else -9999
    return np.nan if v in (-9999, -8888) else v / scale


def parse_igra(sid: str) -> dict:
    """00 UTC soundings 1980-2017 from the IGRA2 por file. Duplicates per date: keep the most levels."""
    keep: dict[int, list] = {}
    with zipfile.ZipFile(RAW / f"{sid}-data.txt.zip") as z, z.open(z.namelist()[0]) as fh:
        lines = io.TextIOWrapper(fh, encoding="ascii", errors="replace")
        for head in lines:
            if not head.startswith("#"):
                continue
            year, mon, day, hour = int(head[13:17]), int(head[18:20]), int(head[21:23]), int(head[24:26])
            nlev = int(head[32:36])
            rows = [next(lines) for _ in range(nlev)]
            if hour != 0 or not (Y0 <= year <= Y1):
                continue
            lev = np.array([[int(r[0]), int(r[1]), _num(r[9:15]), _num(r[16:21]), _num(r[22:27], 10.0),
                             _num(r[34:39], 10.0), _num(r[40:45]), _num(r[46:51], 10.0), _num(r[28:33], 10.0)] for r in rows],
                           dtype=np.float64).reshape(-1, 9)
            date = year * 10000 + mon * 100 + day
            if date not in keep or len(lev) > len(keep[date]):
                keep[date] = lev
    dates = np.array(sorted(keep), dtype=np.int64)
    levs = [keep[d] for d in dates]
    off = np.cumsum([0] + [len(x) for x in levs])
    return {"dates": dates, "off": off, "lev": np.concatenate(levs) if levs else np.zeros((0, 9))}


# columns of lev
LT1, LT2, P, GPH, T, DPD, WDIR, WSPD, RH = range(9)  # RH in percent


def reaches_500(lev: np.ndarray) -> bool:
    p = lev[:, P]
    return bool(np.any(np.isfinite(p) & (p <= 50000.0)))


def availability(rec: dict) -> dict:
    yrs = rec["dates"] // 10000
    ok = np.array([reaches_500(rec["lev"][rec["off"][i]:rec["off"][i + 1]]) for i in range(len(rec["dates"]))])
    out = {}
    for y in YEARS:
        ndays = 366 if (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)) else 365
        n = int(np.sum(ok & (yrs == y)))
        out[int(y)] = {"n_reach500": n, "frac": n / ndays, "qualifies": n >= 0.8 * ndays}
    return out


def metadata_events(sid: str) -> dict:
    """Station moves and radiosonde-system switches from igra2-metadata.txt."""
    moves, switch = [], None
    for line in (RAW / "igra2-metadata.txt").read_text(errors="replace").splitlines():
        if not line.startswith(sid):
            continue
        mt = re.search(r" (\d{4}) (\d\d) (\d\d) (\d\d) (\d) (.*)", line[70:])
        if not mt:
            continue
        y, m, text = int(mt.group(1)), int(mt.group(2)), mt.group(6).upper()
        if "STATION MOVED" in text and Y0 <= y <= Y1:
            moves.append(y + (m - 1) / 12 if m != 99 else float(y))
        if switch is None and 2004 <= y <= 2012 and ("SONDE" in text or "GROUND EQUIP" in text) and \
                any(k in text for k in ("RRS", "RS92", "LMS", "RS-92")):
            switch = y + ((m - 1) / 12 if m != 99 else 0.5)
    return {"moves": moves, "rrs_switch": switch}
