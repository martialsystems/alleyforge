"""NARR 3-hourly STP: OpenDAP CONUS subset, 12-12 UTC daily max, annual sum.

Gensini and Brooks computed STP on the native 32-km Lambert grid after
isobaric-to-AGL interpolation. PSL's public monolevel files do not include
0-1 km SRH or 6 km AGL wind. This ingest uses the published algebraic STP
on NARR surface CAPE/CIN, Bolton SBLCL from 2 m T/Td, NARR 0-3 km storm
relative helicity (hlcy), and 10 m to 500 hPa bulk wind as the 0-6 km
shear proxy. Those two substitutions are documented; the product, CIN
mask, diurnal window, and Theil-Sen gate are otherwise theirs.
"""

from __future__ import annotations

import os
import socket
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from pathlib import Path

import netCDF4 as nc
import numpy as np

from convective_evt.config import (
    GRID_STEP,
    LAT_MAX,
    LAT_MIN,
    LON_MAX,
    LON_MIN,
    NARR_CACHE,
    NARR_LEVEL_500_HPA,
    NARR_MONO_HTTP,
    NARR_MONO_OPENDAP,
    NARR_PRES_OPENDAP,
    STP_ANNUAL_DIR,
    STP_DAY_START_HOUR,
    YEAR_END,
    YEAR_START,
)
from convective_evt.grid import axis
from convective_evt.stp import (
    bulk_wind_difference,
    lcl_height_m,
    significant_tornado_parameter,
)

FILL = -9.0e36
OPEN_RETRIES = 5
# Unbounded fixed-layer STP on these NARR proxies stays below ~30 in clean months.
# A 2006-08 corrupt slab once produced 166 and a 4x annual mean; fail that closed.
IMPLAUSIBLE_STP_MAX = 80.0
# DAP reads can hang with no exception. Fail the attempt and retry.
SOCKET_TIMEOUT_S = 90.0
READ_TIMEOUT_S = 180.0


def hours_to_datetime(hours: np.ndarray) -> np.ndarray:
    """Vectorized hours-since-1800-01-01 -> naive UTC datetime64[h]."""
    # datetime64 arithmetic avoids Python loops on 3-hourly stamps.
    origin = np.datetime64("1800-01-01T00:00", "h")
    return origin + hours.astype(np.int64)


def narr_year_hours(year: int) -> np.ndarray:
    """Regular 3-hourly NARR axis for a calendar year, hours since 1800-01-01.

    Used when OpenDAP cannot even open the yearly monolevel file to read `time`.
    """
    origin = np.datetime64("1800-01-01T00:00", "h")
    start = np.datetime64(f"{int(year):04d}-01-01T00:00", "h")
    nxt = np.datetime64(f"{int(year) + 1:04d}-01-01T00:00", "h")
    n_days = int((nxt - start) / np.timedelta64(1, "D"))
    hours0 = int((start - origin) / np.timedelta64(1, "h"))
    return hours0 + 3.0 * np.arange(n_days * 8)


def convective_day_id(hours: np.ndarray, start_hour: int = STP_DAY_START_HOUR) -> np.ndarray:
    """Integer id of the 12-12 UTC convective day containing each stamp."""
    return np.floor((np.asarray(hours, dtype=np.float64) - start_hour) / 24.0).astype(np.int64)


def convective_day_year(day_id: np.ndarray, start_hour: int = STP_DAY_START_HOUR) -> np.ndarray:
    """Calendar year of the 12 UTC start of each convective day."""
    start = hours_to_datetime(day_id.astype(np.float64) * 24.0 + start_hour)
    return start.astype("datetime64[Y]").astype(int) + 1970


def stp_max_plausible(stp: np.ndarray, limit: float = IMPLAUSIBLE_STP_MAX) -> bool:
    """False when a 3-hourly slab has an STP peak above the clean-month envelope."""
    if not np.isfinite(stp).any():
        return True
    return float(np.nanmax(stp)) <= limit


def sanitize_stp_slab(
    stp: np.ndarray, limit: float = IMPLAUSIBLE_STP_MAX
) -> tuple[np.ndarray, int]:
    """NaN cells above the clean-month envelope. Returns (cleaned, n_masked).

    A few PSL garbage cells (1e76-class fill) must not abort a year. Empty
    slabs after this pass are skipped by the caller, not written.
    """
    arr = np.array(stp, dtype=np.float64, copy=True)
    over = np.isfinite(arr) & (arr > limit)
    n_masked = int(np.count_nonzero(over))
    if n_masked:
        arr[over] = np.nan
    return arr, n_masked


def _clean(arr: np.ndarray) -> np.ndarray:
    out = np.asarray(arr, dtype=np.float64)
    return np.where(np.isfinite(out) & (out > FILL / 10.0), out, np.nan)


@contextmanager
def _quiet_hdf5_probe():
    """Hide netCDF4's local-HDF5 probe on OpenDAP URLs (H5Fis_accessible spam)."""
    devnull = os.open(os.devnull, os.O_WRONLY)
    old = os.dup(2)
    try:
        os.dup2(devnull, 2)
        yield
    finally:
        os.dup2(old, 2)
        os.close(old)
        os.close(devnull)


def _opendap(url: str, retries: int = OPEN_RETRIES) -> nc.Dataset:
    last: Exception | None = None
    socket.setdefaulttimeout(SOCKET_TIMEOUT_S)
    n = max(1, int(retries))
    for attempt in range(n):
        try:
            with _quiet_hdf5_probe():
                return nc.Dataset(url)
        except Exception as exc:  # noqa: BLE001 - remote I/O, retry then raise
            last = exc
            time.sleep(min(2.0 ** attempt, 16.0))
    raise RuntimeError(f"OpenDAP open failed after {n} tries: {url}") from last


def _read_slab(var: nc.Variable, slc: tuple) -> np.ndarray:
    socket.setdefaulttimeout(SOCKET_TIMEOUT_S)
    with ThreadPoolExecutor(max_workers=1) as pool:
        fut = pool.submit(lambda: _clean(np.array(var[slc], dtype=np.float32)))
        return fut.result(timeout=READ_TIMEOUT_S)


def conus_index(cache_dir: Path = NARR_CACHE) -> dict[str, np.ndarray | int]:
    """Lat/lon of the CONUS bbox and the 1°-window mask. Cached after first fetch."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    path = cache_dir / "conus_index.npz"
    if path.exists():
        data = np.load(path)
        return {k: data[k] for k in data.files}
    ds = _opendap(f"{NARR_MONO_OPENDAP}/cape.1979.nc")
    try:
        lat = np.array(ds.variables["lat"][:], dtype=np.float32)
        lon = np.array(ds.variables["lon"][:], dtype=np.float32)
    finally:
        ds.close()
    inside = (lat >= LAT_MIN) & (lat <= LAT_MAX) & (lon >= LON_MIN) & (lon <= LON_MAX)
    ys, xs = np.where(inside)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    lat_b = lat[y0:y1, x0:x1]
    lon_b = lon[y0:y1, x0:x1]
    mask = (lat_b >= LAT_MIN) & (lat_b <= LAT_MAX) & (lon_b >= LON_MIN) & (lon_b <= LON_MAX)
    out = {
        "lat": lat_b,
        "lon": lon_b,
        "mask": mask.astype(np.uint8),
        "y0": np.int32(y0),
        "y1": np.int32(y1),
        "x0": np.int32(x0),
        "x1": np.int32(x1),
    }
    np.savez(path, **out)
    return out


def month_time_slices(hours: np.ndarray) -> list[tuple[int, int, int]]:
    """(month, i0, i1) covering each calendar month in a yearly time axis."""
    dates = hours_to_datetime(hours)
    months = dates.astype("datetime64[M]").astype(int) % 12 + 1
    slices: list[tuple[int, int, int]] = []
    i = 0
    n = len(months)
    while i < n:
        m = int(months[i])
        j = i + 1
        while j < n and int(months[j]) == m:
            j += 1
        slices.append((m, i, j))
        i = j
    return slices


def bin_to_degree(
    values: np.ndarray, lat: np.ndarray, lon: np.ndarray, mask: np.ndarray
) -> np.ndarray:
    """Mean of native-grid values in each 1° cell of the Stage 0 window."""
    glons, glats = axis()
    n_lat, n_lon = len(glats), len(glons)
    acc = np.zeros((n_lat, n_lon), dtype=np.float64)
    cnt = np.zeros((n_lat, n_lon), dtype=np.float64)
    lat_i = np.floor((lat - LAT_MIN) / GRID_STEP).astype(np.int32)
    lon_i = np.floor((lon - LON_MIN) / GRID_STEP).astype(np.int32)
    ok = (
        mask.astype(bool)
        & np.isfinite(values)
        & (lat_i >= 0)
        & (lat_i < n_lat)
        & (lon_i >= 0)
        & (lon_i < n_lon)
    )
    np.add.at(acc, (lat_i[ok], lon_i[ok]), values[ok])
    np.add.at(cnt, (lat_i[ok], lon_i[ok]), 1.0)
    out = np.full((n_lat, n_lon), np.nan, dtype=np.float64)
    good = cnt > 0
    out[good] = acc[good] / cnt[good]
    return out


def accumulate_daily_max(
    hours: np.ndarray,
    stp: np.ndarray,
    store: dict[int, np.ndarray],
) -> None:
    """In-place: store[day_id] = max(existing, this-step STP) on the native bbox."""
    day_ids = convective_day_id(hours)
    for i, did in enumerate(day_ids):
        key = int(did)
        slab = stp[i]
        if key not in store:
            store[key] = np.array(slab, dtype=np.float64, copy=True)
        else:
            np.fmax(store[key], slab, out=store[key])


def annual_sum_from_daily(
    store: dict[int, np.ndarray], year: int
) -> np.ndarray:
    years = convective_day_year(np.fromiter(store.keys(), dtype=np.int64))
    keys = [k for k, y in zip(store.keys(), years, strict=True) if int(y) == year]
    if not keys:
        raise RuntimeError(f"no convective days accumulated for {year}")
    acc = np.zeros_like(store[keys[0]], dtype=np.float64)
    for k in keys:
        slab = store[k]
        acc += np.where(np.isfinite(slab), slab, 0.0)
    return acc


def mono_filename(var: str, year: int) -> str:
    return {
        "cape": f"cape.{year}.nc",
        "cin": f"cin.{year}.nc",
        "hlcy": f"hlcy.{year}.nc",
        "air": f"air.2m.{year}.nc",
        "dpt": f"dpt.2m.{year}.nc",
        "u10": f"uwnd.10m.{year}.nc",
        "v10": f"vwnd.10m.{year}.nc",
    }[var]


def _mono_url(var: str, year: int) -> str:
    return f"{NARR_MONO_OPENDAP}/{mono_filename(var, year)}"


def _mono_http_url(var: str, year: int) -> str:
    return f"{NARR_MONO_HTTP}/{mono_filename(var, year)}"


def _var_name(key: str) -> str:
    return {
        "cape": "cape",
        "cin": "cin",
        "hlcy": "hlcy",
        "air": "air",
        "dpt": "dpt",
        "u10": "uwnd",
        "v10": "vwnd",
    }[key]


def jan1_pre12_slice(hours: np.ndarray, year: int) -> tuple[int, int] | None:
    """Index slice for Jan 1 00:00-09:59 UTC of `year` (before the 12Z day cut)."""
    dts = hours_to_datetime(hours)
    start = np.datetime64(f"{int(year):04d}-01-01T00")
    end = np.datetime64(f"{int(year):04d}-01-01T10")
    mask = (dts >= start) & (dts < end)
    if not np.any(mask):
        return None
    idx = np.flatnonzero(mask)
    return int(idx[0]), int(idx[-1]) + 1


def stitch_next_jan_morning(
    year: int,
    daily: dict[int, np.ndarray],
    y0: int,
    y1: int,
    x0: int,
    x1: int,
    mono_keys: tuple[str, ...],
) -> None:
    """Fold Jan 1 00-09 UTC of Y+1 into the Dec 31 12Z convective day of Y."""
    next_year = year + 1
    cape_ds = _opendap(_mono_url("cape", next_year))
    try:
        hours_n = np.array(cape_ds.variables["time"][:], dtype=np.float64)
    finally:
        cape_ds.close()
    sl = jan1_pre12_slice(hours_n, next_year)
    if sl is None:
        return
    i0, i1 = sl
    fields = _fetch_month_fields(
        next_year, 1, i0, i1, y0, y1, x0, x1, mono_keys
    )
    u500, v500 = fields.pop("u500"), fields.pop("v500")
    n = min(i1 - i0, u500.shape[0], fields["cape"].shape[0])
    lcl = lcl_height_m(fields["air"][:n], fields["dpt"][:n])
    bwd = bulk_wind_difference(
        fields["u10"][:n], fields["v10"][:n], u500[:n], v500[:n]
    )
    stp = significant_tornado_parameter(
        fields["cape"][:n],
        lcl,
        fields["hlcy"][:n],
        bwd,
        fields["cin"][:n],
    )
    if not stp_max_plausible(stp):
        peak = float(np.nanmax(stp))
        raise RuntimeError(
            f"implausible stitch stp_max={peak:.1f} (limit {IMPLAUSIBLE_STP_MAX})"
        )
    accumulate_daily_max(hours_n[i0 : i0 + n], stp, daily)
    print(
        f"  stitch {next_year}-01-01 00-09 n={n} into {year} convective day",
        flush=True,
    )


def process_year(
    year: int,
    index: dict[str, np.ndarray | int] | None = None,
    out_dir: Path = STP_ANNUAL_DIR,
) -> np.ndarray:
    """Annual sum of 12-12 UTC diurnal-max STP on the 1° Stage 0 grid."""
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"stp_{year}.npz"
    if dest.exists():
        return np.load(dest)["annual"]

    idx = index or conus_index()
    y0, y1 = int(idx["y0"]), int(idx["y1"])
    x0, x1 = int(idx["x0"]), int(idx["x1"])
    lat = np.asarray(idx["lat"])
    lon = np.asarray(idx["lon"])
    mask = np.asarray(idx["mask"]).astype(bool)

    cape_ds = _opendap(_mono_url("cape", year))
    try:
        hours = np.array(cape_ds.variables["time"][:], dtype=np.float64)
    finally:
        cape_ds.close()
    slices = month_time_slices(hours)
    daily: dict[int, np.ndarray] = {}
    mono_keys = ("cape", "cin", "hlcy", "air", "dpt", "u10", "v10")

    for month, i0, i1 in slices:
        last: Exception | None = None
        for attempt in range(OPEN_RETRIES):
            t_month = time.time()
            try:
                fields = _fetch_month_fields(
                    year, month, i0, i1, y0, y1, x0, x1, mono_keys
                )
                u500, v500 = fields.pop("u500"), fields.pop("v500")
                n = min(i1 - i0, u500.shape[0], fields["cape"].shape[0])
                lcl = lcl_height_m(fields["air"][:n], fields["dpt"][:n])
                bwd = bulk_wind_difference(
                    fields["u10"][:n], fields["v10"][:n], u500[:n], v500[:n]
                )
                stp = significant_tornado_parameter(
                    fields["cape"][:n],
                    lcl,
                    fields["hlcy"][:n],
                    bwd,
                    fields["cin"][:n],
                )
                if not stp_max_plausible(stp):
                    peak = float(np.nanmax(stp))
                    raise RuntimeError(
                        f"implausible stp_max={peak:.1f} (limit {IMPLAUSIBLE_STP_MAX})"
                    )
                accumulate_daily_max(hours[i0 : i0 + n], stp, daily)
                print(
                    f"  {year}-{month:02d} n={n} stp_max={float(np.nanmax(stp)):.2f} "
                    f"s={time.time() - t_month:.0f}",
                    flush=True,
                )
                last = None
                break
            except Exception as exc:  # noqa: BLE001
                last = exc
                print(f"  {year}-{month:02d} retry {attempt + 1}: {exc}", flush=True)
                time.sleep(min(2.0 ** attempt, 16.0))
        if last is not None:
            raise RuntimeError(f"{year}-{month:02d} failed") from last

    stitch_next_jan_morning(year, daily, y0, y1, x0, x1, mono_keys)

    native = annual_sum_from_daily(daily, year)
    annual = bin_to_degree(native, lat, lon, mask)
    np.savez_compressed(
        dest,
        annual=annual,
        year=np.int32(year),
        source="NARR_PSL_opendap",
        srh="hlcy_0_3km",
        bwd="10m_minus_500hPa",
        cin_mask="abs(CIN)>=50",
        day_start_utc=np.int32(STP_DAY_START_HOUR),
    )
    return annual


def _fetch_one_mono(
    key: str, year: int, i0: int, i1: int, y0: int, y1: int, x0: int, x1: int
) -> tuple[str, np.ndarray]:
    last: Exception | None = None
    for attempt in range(OPEN_RETRIES):
        ds = None
        try:
            ds = _opendap(_mono_url(key, year))
            arr = _read_slab(
                ds.variables[_var_name(key)],
                (slice(i0, i1), slice(y0, y1), slice(x0, x1)),
            )
            return key, arr
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(min(2.0 ** attempt, 16.0))
        finally:
            if ds is not None:
                try:
                    ds.close()
                except Exception:  # noqa: BLE001
                    pass
    raise RuntimeError(f"{key} {year} failed after {OPEN_RETRIES} tries") from last


def _fetch_month_fields(
    year: int,
    month: int,
    i0: int,
    i1: int,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
    mono_keys: tuple[str, ...],
) -> dict[str, np.ndarray]:
    """Fetch one month of monolevel fields plus 500 hPa wind (2 workers)."""
    out: dict[str, np.ndarray] = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        futs = [
            pool.submit(_fetch_one_mono, k, year, i0, i1, y0, y1, x0, x1)
            for k in mono_keys
        ]
        futs.append(pool.submit(_read_500, year, month, y0, y1, x0, x1))
        for fut in as_completed(futs):
            val = fut.result()
            if isinstance(val, tuple) and len(val) == 2 and isinstance(val[0], str):
                out[val[0]] = val[1]
            else:
                out["u500"], out["v500"] = val
    missing = [k for k in (*mono_keys, "u500", "v500") if k not in out]
    if missing:
        raise RuntimeError(f"{year}-{month:02d} missing fields: {missing}")
    return out


def _read_500(
    year: int, month: int, y0: int, y1: int, x0: int, x1: int
) -> tuple[np.ndarray, np.ndarray]:
    last: Exception | None = None
    for attempt in range(OPEN_RETRIES):
        u_ds = v_ds = None
        try:
            u_url = f"{NARR_PRES_OPENDAP}/uwnd.{year}{month:02d}.nc"
            v_url = f"{NARR_PRES_OPENDAP}/vwnd.{year}{month:02d}.nc"
            u_ds = _opendap(u_url)
            lev = np.array(u_ds.variables["level"][:], dtype=np.float32)
            k = int(np.argmin(np.abs(lev - NARR_LEVEL_500_HPA)))
            if abs(float(lev[k]) - NARR_LEVEL_500_HPA) > 1.0:
                raise RuntimeError(f"no 500 hPa level in {u_url}: {lev}")
            u = _read_slab(u_ds.variables["uwnd"], (slice(None), k, slice(y0, y1), slice(x0, x1)))
            u_ds.close()
            u_ds = None
            v_ds = _opendap(v_url)
            v = _read_slab(v_ds.variables["vwnd"], (slice(None), k, slice(y0, y1), slice(x0, x1)))
            return u, v
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(min(2.0 ** attempt, 16.0))
        finally:
            for ds in (u_ds, v_ds):
                if ds is not None:
                    try:
                        ds.close()
                    except Exception:  # noqa: BLE001
                        pass
    raise RuntimeError(f"500 hPa {year}-{month:02d} failed after {OPEN_RETRIES} tries") from last


def load_or_build_cube(
    year0: int = YEAR_START,
    year1: int = YEAR_END,
    out_dir: Path = STP_ANNUAL_DIR,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (years, cube) with cube shaped (n_year, n_lat, n_lon)."""
    idx = conus_index()
    years = np.arange(year0, year1 + 1)
    glons, glats = axis()
    cube = np.full((len(years), len(glats), len(glons)), np.nan)
    for i, year in enumerate(years):
        print(f"STP {year}", flush=True)
        cube[i] = process_year(int(year), index=idx, out_dir=out_dir)
    return years, cube
