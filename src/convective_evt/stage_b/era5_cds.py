# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Month-at-a-time CDS ingest: retrieve, reduce, delete raw files.

One CONUS month of 3-hourly single-level + pressure-level fields is pulled,
converted to 12-12 UTC diurnal-max STP, then the NetCDFs are removed
before the next month. Only the 1° annual cube is kept.
"""

from __future__ import annotations

import calendar
import os
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr

from convective_evt.config import LAT_MAX, LAT_MIN, LON_MAX, LON_MIN, STP_DAY_START_HOUR
from convective_evt.narr_stp import bin_to_degree
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5 import era5_factor_slice
from convective_evt.stage_b.term_split import TERM_NAMES, term_annual_path

CDS_URL = "https://cds.climate.copernicus.eu/api"
AREA = [LAT_MAX, LON_MIN, LAT_MIN, LON_MAX]  # N, W, S, E
TIMES = [f"{h:02d}:00" for h in range(0, 24, 3)]
DAYS = [f"{d:02d}" for d in range(1, 32)]
PRESSURE_LEVELS = [
    "1000", "975", "950", "925", "900", "875", "850", "825", "800",
    "775", "750", "700", "650", "600", "550", "500", "450",
]
SL_VARS = [
    "convective_available_potential_energy",
    "convective_inhibition",
    "2m_temperature",
    "2m_dewpoint_temperature",
    "10m_u_component_of_wind",
    "10m_v_component_of_wind",
    "geopotential",
]
PL_VARS = [
    "u_component_of_wind",
    "v_component_of_wind",
    "geopotential",
]
SL_ALIASES = {
    "cape": ("cape", "convective_available_potential_energy"),
    "cin": ("cin", "convective_inhibition"),
    "t2": ("t2m", "2m_temperature"),
    "td": ("d2m", "2m_dewpoint_temperature"),
    "u10": ("u10", "10m_u_component_of_wind"),
    "v10": ("v10", "10m_v_component_of_wind"),
    "zsfc": ("z", "geopotential"),
}
PL_ALIASES = {
    "u": ("u", "u_component_of_wind"),
    "v": ("v", "v_component_of_wind"),
    "z": ("z", "geopotential"),
}


def cds_rc_path() -> Path:
    override = os.environ.get("CDSAPI_RC")
    if override:
        return Path(override)
    return Path.home() / ".cdsapirc"


def cds_configured() -> bool:
    p = cds_rc_path()
    return p.is_file() and p.stat().st_size > 0


def sl_request(year: int, month: int, days: list[str] | None = None) -> dict[str, Any]:
    return {
        "product_type": ["reanalysis"],
        "variable": list(SL_VARS),
        "year": [f"{year:04d}"],
        "month": [f"{month:02d}"],
        "day": list(days) if days is not None else list(DAYS),
        "time": list(TIMES),
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": list(AREA),
    }


def pl_request(year: int, month: int, days: list[str] | None = None) -> dict[str, Any]:
    req = sl_request(year, month, days)
    req["variable"] = list(PL_VARS)
    req["pressure_level"] = list(PRESSURE_LEVELS)
    return req


def month_day_chunks(year: int, month: int, width: int = 7) -> list[list[str]]:
    """Split a month into day lists so pressure-level requests stay under CDS cost limits."""
    n = calendar.monthrange(year, month)[1]
    chunks: list[list[str]] = []
    start = 1
    while start <= n:
        stop = min(start + width - 1, n)
        chunks.append([f"{d:02d}" for d in range(start, stop + 1)])
        start = stop + 1
    return chunks


def month_paths(cache: Path, year: int, month: int) -> tuple[Path, Path]:
    sl = cache / f"era5_sl_{year:04d}_{month:02d}.nc"
    pl = cache / f"era5_pl_{year:04d}_{month:02d}.nc"
    return sl, pl


def week_pl_path(cache: Path, year: int, month: int, days: list[str]) -> Path:
    return cache / f"era5_pl_{year:04d}_{month:02d}_{days[0]}-{days[-1]}.nc"


def retrieve_one(dataset: str, request: dict[str, Any], dest: Path) -> Path:
    if dest.is_file() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    import cdsapi

    tmp = dest.with_suffix(dest.suffix + ".part")
    if tmp.exists():
        tmp.unlink()
    client = cdsapi.Client()
    try:
        client.retrieve(dataset, request, str(tmp))
    except Exception as exc:
        msg = str(exc).lower()
        if tmp.exists():
            tmp.unlink()
        if "cost limit" in msg or "too large" in msg:
            raise RuntimeError(
                f"CDS refused {dataset}: request too large. "
                "Pressure-level pulls are split into week-long chunks."
            ) from exc
        if "licence" in msg:
            raise RuntimeError(
                f"CDS refused {dataset}: accept the dataset licence at "
                f"https://cds.climate.copernicus.eu/datasets/{dataset}?tab=download "
                "then rerun."
            ) from exc
        raise
    tmp.replace(dest)
    return dest


def _pick(ds: xr.Dataset, names: tuple[str, ...]) -> xr.DataArray:
    for n in names:
        if n in ds:
            return ds[n]
    raise KeyError(f"none of {names} in {list(ds.data_vars)}")


def _lonlat(ds: xr.Dataset) -> tuple[np.ndarray, np.ndarray]:
    lon_name = "longitude" if "longitude" in ds.coords else "lon"
    lat_name = "latitude" if "latitude" in ds.coords else "lat"
    lon = np.asarray(ds[lon_name].values, dtype=np.float64)
    lat = np.asarray(ds[lat_name].values, dtype=np.float64)
    lon = np.where(lon > 180.0, lon - 360.0, lon)
    return lon, lat


def _time(ds: xr.Dataset) -> np.ndarray:
    for n in ("valid_time", "time"):
        if n in ds.coords or n in ds.variables:
            return np.asarray(ds[n].values)
    raise KeyError("no time coordinate")


def _level_axis(da: xr.DataArray) -> np.ndarray:
    for n in ("pressure_level", "level"):
        if n in da.coords:
            return np.asarray(da[n].values, dtype=np.float64)
    raise KeyError("no pressure level coordinate")


def _align_levels(u: xr.DataArray, v: xr.DataArray, z: xr.DataArray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (lev, y, x) arrays sorted so height increases (pressure decreases)."""
    lev = _level_axis(u)
    order = np.argsort(lev)[::-1]  # 1000 .. 450, near-surface first
    def take(da: xr.DataArray) -> np.ndarray:
        arr = np.asarray(da.values, dtype=np.float64)
        # (time, lev, lat, lon) or (lev, lat, lon)
        if arr.ndim == 4:
            return arr[:, order]
        if arr.ndim == 3:
            return arr[order]
        raise ValueError(f"unexpected wind rank {arr.ndim}")

    return take(u), take(v), take(z)


def convective_day_dates(times: np.ndarray, start_hour: int = STP_DAY_START_HOUR) -> np.ndarray:
    """12 UTC convective-day start date for each timestamp."""
    t = np.asarray(times, dtype="datetime64[h]")
    shifted = t - np.timedelta64(start_hour, "h")
    return shifted.astype("datetime64[D]")


def _daily_max(store: dict[np.datetime64, np.ndarray], key: np.datetime64, slab: np.ndarray) -> None:
    arr = np.asarray(slab, dtype=np.float64)
    if key not in store:
        store[key] = np.array(arr, copy=True)
    else:
        np.fmax(store[key], arr, out=store[key])


def accumulate_month(
    sl_path: Path,
    pl_path: Path,
    store: dict[np.datetime64, np.ndarray],
    factor_stores: dict[str, dict[np.datetime64, np.ndarray]] | None = None,
) -> int:
    """Add one month of 3-hourly STP into the daily-max store. Returns n times."""
    sl = xr.open_dataset(sl_path)
    pl = xr.open_dataset(pl_path)
    try:
        cape = np.asarray(_pick(sl, SL_ALIASES["cape"]).values, dtype=np.float64)
        cin = np.asarray(_pick(sl, SL_ALIASES["cin"]).values, dtype=np.float64)
        t2 = np.asarray(_pick(sl, SL_ALIASES["t2"]).values, dtype=np.float64)
        td = np.asarray(_pick(sl, SL_ALIASES["td"]).values, dtype=np.float64)
        zsfc = np.asarray(_pick(sl, SL_ALIASES["zsfc"]).values, dtype=np.float64)
        u10 = np.asarray(_pick(sl, SL_ALIASES["u10"]).values, dtype=np.float64)
        v10 = np.asarray(_pick(sl, SL_ALIASES["v10"]).values, dtype=np.float64)
        u = _pick(pl, PL_ALIASES["u"])
        v = _pick(pl, PL_ALIASES["v"])
        z = _pick(pl, PL_ALIASES["z"])
        uu, vv, zz = _align_levels(u, v, z)
        t_sl = np.asarray(_time(sl), dtype="datetime64[h]")
        t_pl = np.asarray(_time(pl), dtype="datetime64[h]")
        if zsfc.ndim == 3:
            pass
        elif zsfc.ndim == 2:
            zsfc = np.broadcast_to(zsfc, cape.shape)
        else:
            raise ValueError(f"surface geopotential rank {zsfc.ndim}")
        if u10.ndim == 2:
            u10 = np.broadcast_to(u10, cape.shape)
        if v10.ndim == 2:
            v10 = np.broadcast_to(v10, cape.shape)
        if uu.ndim == 3:
            uu = uu[None, ...]
            vv = vv[None, ...]
            zz = zz[None, ...]
        sl_index = {np.datetime64(t, "h"): i for i, t in enumerate(t_sl)}
        n = 0
        for j, t in enumerate(t_pl):
            i = sl_index.get(np.datetime64(t, "h"))
            if i is None:
                continue
            fac = era5_factor_slice(
                cape[i],
                cin[i],
                t2[i],
                td[i],
                uu[j],
                vv[j],
                zz[j],
                zsfc[i],
                u10[i],
                v10[i],
            )
            key = np.datetime64(convective_day_dates(np.array([t]))[0], "D")
            _daily_max(store, key, fac["stp"])
            if factor_stores is not None:
                for name in TERM_NAMES:
                    _daily_max(factor_stores[name], key, fac[name])
            n += 1
        if n == 0:
            raise RuntimeError(f"no overlapping times in {sl_path.name} and {pl_path.name}")
        return n
    finally:
        sl.close()
        pl.close()


def annual_from_daily(store: dict[np.datetime64, np.ndarray], year: int) -> np.ndarray:
    keys = [k for k in store if int(str(k)[:4]) == year]
    if not keys:
        raise RuntimeError(f"no convective days for {year}")
    acc = np.zeros_like(store[keys[0]], dtype=np.float64)
    for k in keys:
        slab = store[k]
        acc += np.where(np.isfinite(slab), slab, 0.0)
    return acc


def bin_native(annual_native: np.ndarray, sl_path: Path) -> np.ndarray:
    sl = xr.open_dataset(sl_path)
    try:
        lon, lat = _lonlat(sl)
        if lon.ndim == 1 and lat.ndim == 1:
            lon2, lat2 = np.meshgrid(lon, lat)
        else:
            lon2, lat2 = lon, lat
        mask = (
            (lat2 >= LAT_MIN)
            & (lat2 <= LAT_MAX)
            & (lon2 >= LON_MIN)
            & (lon2 <= LON_MAX)
        )
        return bin_to_degree(annual_native, lat2, lon2, mask)
    finally:
        sl.close()


def unlink_raw(paths: list[Path]) -> None:
    for p in paths:
        if p.is_file():
            p.unlink()


def _emit_progress(
    cfg: StageBConfig,
    *,
    year: int,
    month: int,
    chunk: str | None = None,
    phase: str = "retrieve_sl",
) -> None:
    try:
        from convective_evt.stage_b.progress import write_live

        write_live(cfg, year=year, month=month, chunk=chunk, phase=phase)
    except Exception as exc:
        print(f"progress write skipped: {type(exc).__name__}", flush=True)


def process_year(
    year: int,
    *,
    months: list[int] | None = None,
    cfg: StageBConfig | None = None,
    retrieve: bool = True,
    keep_raw: bool = False,
) -> Path:
    """Fetch each month, reduce, delete raw, write the 1° annual cube."""
    cfg = cfg or StageBConfig()
    cfg.cds_cache.mkdir(parents=True, exist_ok=True)
    cfg.era5_annual_dir.mkdir(parents=True, exist_ok=True)
    months = months or list(range(1, 13))
    if months == list(range(1, 13)):
        dest = cfg.era5_annual_dir / f"era5_stp_{year}.npz"
    else:
        tag = "-".join(f"{m:02d}" for m in months)
        dest = cfg.era5_annual_dir / f"era5_stp_{year}_m{tag}.npz"
    store: dict[np.datetime64, np.ndarray] = {}
    factor_stores = {name: {} for name in TERM_NAMES}
    lat2: np.ndarray | None = None
    lon2: np.ndarray | None = None
    for month in months:
        if month < 1 or month > 12:
            raise ValueError(month)
        sl, _pl_month = month_paths(cfg.cds_cache, year, month)
        _emit_progress(cfg, year=year, month=month, phase="retrieve_sl")
        if retrieve:
            retrieve_one("reanalysis-era5-single-levels", sl_request(year, month), sl)
        if not sl.is_file():
            raise FileNotFoundError(f"missing single-level month {year}-{month:02d}")
        if lat2 is None:
            with xr.open_dataset(sl) as snap:
                lon, lat = _lonlat(snap)
                if lon.ndim == 1 and lat.ndim == 1:
                    lon2, lat2 = np.meshgrid(lon, lat)
                else:
                    lon2, lat2 = lon, lat
        n_month = 0
        sl_m, pl_month = month_paths(cfg.cds_cache, year, month)
        for days in month_day_chunks(year, month):
            pl = week_pl_path(cfg.cds_cache, year, month, days)
            used_full_month = False
            if retrieve:
                _emit_progress(
                    cfg,
                    year=year,
                    month=month,
                    chunk=f"{days[0]}-{days[-1]}",
                    phase="retrieve_pl",
                )
                retrieve_one(
                    "reanalysis-era5-pressure-levels",
                    pl_request(year, month, days),
                    pl,
                )
            elif not pl.is_file() and pl_month.is_file():
                pl = pl_month
                used_full_month = True
            if not pl.is_file():
                raise FileNotFoundError(f"missing pressure-level {pl.name}")
            _emit_progress(
                cfg,
                year=year,
                month=month,
                chunk=f"{days[0]}-{days[-1]}",
                phase="reduce",
            )
            n_month += accumulate_month(sl, pl, store, factor_stores)
            print(
                f"{year}-{month:02d} {days[0]}-{days[-1]}: "
                f"times={n_month} days={len(store)} raw_pl={pl.stat().st_size}"
            )
            if not keep_raw and pl != pl_month:
                unlink_raw([pl])
            if used_full_month:
                break
        if not keep_raw:
            unlink_raw([sl, pl_month])
    if lat2 is None or lon2 is None:
        raise RuntimeError("no months processed")
    annual_native = annual_from_daily(store, year)
    mask = (
        (lat2 >= LAT_MIN) & (lat2 <= LAT_MAX) & (lon2 >= LON_MIN) & (lon2 <= LON_MAX)
    )
    annual_1deg = bin_to_degree(annual_native, lat2, lon2, mask)
    if not dest.is_file():
        np.savez(
            dest,
            annual=annual_1deg,
            year=np.int32(year),
            source=np.array("ERA5_CDS_true_layers"),
            srh=np.array("0-1 km AGL SRH, Bunkers RM"),
            bwd=np.array("10 m to 6 km AGL"),
            day_window=np.array("12-12 UTC diurnal max, annual sum"),
        )
    term_dir = cfg.term_split_dir
    term_dir.mkdir(parents=True, exist_ok=True)
    for name in TERM_NAMES:
        native = annual_from_daily(factor_stores[name], year)
        annual = bin_to_degree(native, lat2, lon2, mask)
        np.savez_compressed(
            term_annual_path(term_dir, "era5", name, year),
            annual=annual,
            year=np.int32(year),
            source=np.array("ERA5_true_layer_terms"),
            term=np.array(name),
            lcl=np.array("(2000-SBLCL)/1000"),
            accumulation=np.array("daily max of factor, then annual sum"),
        )
    if not keep_raw:
        leftovers = list(cfg.cds_cache.glob(f"era5_*_{year:04d}_*.nc")) + list(
            cfg.cds_cache.glob(f"era5_*_{year:04d}_*.nc.part")
        )
        unlink_raw(leftovers)
    print(dest)
    _emit_progress(cfg, year=year, month=months[-1], phase="write")
    return dest
