# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""NARR true 0-1 km SRH and 0-6 km BWD from pressure-level u, v, Z.

Stage 0 stays frozen on the hlcy / 10 m-500 hPa proxies. This path pulls
PSL pressure `uwnd`/`vwnd`/`hgt` plus time-invariant `hgt.sfc`, converts
Z to AGL in metres (NARR hgt is already gpm, not m² s⁻²), splices the
10 m wind, and reuses `stage_b.layers` (same Bunkers RM / SRH / BWD as
ERA5). CAPE, CIN, and 2 m T/Td stay monolevel. Hybrid/native RDA files
are not used.

OpenDAP CONUS + levels to 250 hPa is the default. A month that times out
falls back to HTTP of the three full North-America files, subset, delete.
Only the 1° annual cube is kept.
"""

from __future__ import annotations

import os
import time
import urllib.request
from pathlib import Path

import netCDF4 as nc
import numpy as np

from convective_evt.config import (
    NARR_CACHE,
    NARR_FIXED_HTTP,
    NARR_FIXED_OPENDAP,
    NARR_PRES_HTTP,
    NARR_PRES_OPENDAP,
)
from convective_evt.narr_stp import (
    OPEN_RETRIES,
    SOCKET_TIMEOUT_S,
    _fetch_one_mono,
    _mono_http_url,
    _mono_url,
    _opendap,
    _read_slab,
    _var_name,
    accumulate_daily_max,
    annual_sum_from_daily,
    bin_to_degree,
    conus_index,
    convective_day_id,
    mono_filename,
    month_time_slices,
    narr_year_hours,
    sanitize_stp_slab,
)
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.layers import (
    height_agl_gpm,
    splice_surface_wind,
    srh01_bunkers,
    bwd06,
)
from convective_evt.stp import lcl_height_m, significant_tornado_parameter

# 6 km AGL over ~3.7 km Rockies is ~9.7 km MSL. 250 hPa sits above that.
LEVEL_TOP_HPA = 250.0
MONO_KEYS = ("cape", "cin", "air", "dpt", "u10", "v10")
PRES_VARS = ("uwnd", "vwnd", "hgt")
DAY_STEPS = 8
HTTP_MIN_BYTES = 50_000_000
MONO_HTTP_MIN_BYTES = 5_000_000


def prefer_http() -> bool:
    """Set ALLEYFORGE_NARR_HTTP=1 to use HTTP instead of OPeNDAP. PSL OPeNDAP hangs; HTTP does not."""
    return os.environ.get("ALLEYFORGE_NARR_HTTP", "").strip().lower() in {
        "1",
        "true",
        "yes",
    }


def narr_true_path(directory: Path, year: int) -> Path:
    return directory / f"narr_true_stp_{year}.npz"


def daily_checkpoint(directory: Path, year: int) -> Path:
    return directory / f"narr_true_daily_{year}.npz"


def load_surface_height(
    index: dict[str, np.ndarray | int], cache_dir: Path = NARR_CACHE
) -> np.ndarray:
    """CONUS-bbox surface geopotential height (m). Cached after first fetch."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    dest = cache_dir / "hgt.sfc.conus.npy"
    if dest.is_file():
        return np.load(dest)
    y0, y1 = int(index["y0"]), int(index["y1"])
    x0, x1 = int(index["x0"]), int(index["x1"])
    raw = cache_dir / "hgt.sfc.nc"
    if not raw.is_file() or raw.stat().st_size <= 0:
        _http_download(f"{NARR_FIXED_HTTP}/hgt.sfc.nc", raw)
    try:
        ds = nc.Dataset(raw)
        try:
            arr = np.array(ds.variables["hgt"][0, y0:y1, x0:x1], dtype=np.float64)
        finally:
            ds.close()
    except Exception:  # noqa: BLE001 - local file corrupt; OpenDAP
        ds = _opendap(f"{NARR_FIXED_OPENDAP}/hgt.sfc.nc")
        try:
            arr = np.array(ds.variables["hgt"][0, y0:y1, x0:x1], dtype=np.float64)
        finally:
            ds.close()
    arr = np.where(np.isfinite(arr) & (arr >= 0.0) & (arr < 8000.0), arr, np.nan)
    np.save(dest, arr)
    return arr


def _http_download(url: str, dest: Path, retries: int = OPEN_RETRIES) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    last: Exception | None = None
    req = urllib.request.Request(url, headers={"User-Agent": "alleyforge-narr-true/1.0"})
    for attempt in range(max(1, int(retries))):
        tmp = dest.with_suffix(dest.suffix + ".part")
        if tmp.exists():
            tmp.unlink()
        try:
            with urllib.request.urlopen(req, timeout=SOCKET_TIMEOUT_S) as src, tmp.open("wb") as out:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    out.write(chunk)
            if tmp.stat().st_size < MONO_HTTP_MIN_BYTES and "monolevel" in url:
                raise RuntimeError(f"HTTP {url} too small: {tmp.stat().st_size}")
            tmp.replace(dest)
            return dest
        except Exception as exc:  # noqa: BLE001
            last = exc
            print(f"  HTTP retry {attempt + 1}: {exc}", flush=True)
            time.sleep(min(2.0 ** attempt, 30.0))
            if tmp.exists():
                tmp.unlink()
    raise RuntimeError(f"HTTP {url} failed after {retries} tries") from last


def _level_slice(ds: nc.Dataset) -> tuple[int, int, np.ndarray]:
    lev = np.array(ds.variables["level"][:], dtype=np.float32)
    keep = np.where(lev >= LEVEL_TOP_HPA)[0]
    if keep.size < 4:
        raise RuntimeError(f"too few levels at/below {LEVEL_TOP_HPA} hPa: {lev}")
    return int(keep[0]), int(keep[-1]) + 1, lev[keep]


def _read_pres_chunk(
    var: str,
    year: int,
    month: int,
    t0: int,
    t1: int,
    k0: int,
    k1: int,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
    local: Path | None = None,
) -> np.ndarray:
    last: Exception | None = None
    for attempt in range(OPEN_RETRIES):
        ds = None
        try:
            if local is not None:
                ds = nc.Dataset(local)
            else:
                ds = _opendap(f"{NARR_PRES_OPENDAP}/{var}.{year}{month:02d}.nc")
            return _read_slab(
                ds.variables[var],
                (slice(t0, t1), slice(k0, k1), slice(y0, y1), slice(x0, x1)),
            )
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(min(2.0 ** attempt, 16.0))
        finally:
            if ds is not None:
                try:
                    ds.close()
                except Exception:  # noqa: BLE001
                    pass
    raise RuntimeError(
        f"{var} {year}-{month:02d}[{t0}:{t1}] failed after {OPEN_RETRIES} tries"
    ) from last


def _nc_readable(path: Path) -> bool:
    ds = None
    try:
        ds = nc.Dataset(path)
        return True
    except Exception:  # noqa: BLE001
        return False
    finally:
        if ds is not None:
            try:
                ds.close()
            except Exception:  # noqa: BLE001
                pass


def _ensure_http_month(var: str, year: int, month: int, cache: Path) -> Path:
    dest = cache / f"{var}.{year}{month:02d}.nc"
    url = f"{NARR_PRES_HTTP}/{var}.{year}{month:02d}.nc"
    if dest.is_file() and dest.stat().st_size >= HTTP_MIN_BYTES and _nc_readable(dest):
        return dest
    if dest.is_file():
        print(f"  corrupt {dest.name}; re-fetch", flush=True)
        dest.unlink()
    print(f"  HTTP {var}.{year}{month:02d}.nc", flush=True)
    out = _http_download(url, dest)
    if not _nc_readable(out):
        out.unlink(missing_ok=True)
        raise RuntimeError(f"HTTP {out.name} is not a readable NetCDF")
    return out


def _unlink(paths: list[Path]) -> None:
    for p in paths:
        if p.is_file():
            p.unlink()


def _save_daily(path: Path, daily: dict[int, np.ndarray]) -> None:
    if not daily:
        return
    keys = np.fromiter(daily.keys(), dtype=np.int64)
    slabs = np.stack([daily[int(k)] for k in keys], axis=0)
    np.savez_compressed(path, keys=keys, slabs=slabs)


def _load_daily(path: Path) -> dict[int, np.ndarray]:
    blob = np.load(path)
    keys = np.asarray(blob["keys"])
    # Decompress once. Indexing the npz key per day re-inflates the zip ~N times.
    slabs = np.array(blob["slabs"], copy=True)
    return {int(k): slabs[i] for i, k in enumerate(keys)}


def stp_from_narr_true(
    cape: np.ndarray,
    cin: np.ndarray,
    t2: np.ndarray,
    td2: np.ndarray,
    u10: np.ndarray,
    v10: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    hgt: np.ndarray,
    z_sfc: np.ndarray,
) -> np.ndarray:
    """One or more times: winds/hgt (..., lev, y, x), surface (y, x)."""
    # (..., lev, y, x) -> (..., y, x, lev); Z_sfc broadcasts on the last axis.
    z_t = height_agl_gpm(np.moveaxis(hgt, -3, -1), np.asarray(z_sfc, dtype=np.float64)[..., None])
    u_t = np.moveaxis(np.asarray(u, dtype=np.float64), -3, -1)
    v_t = np.moveaxis(np.asarray(v, dtype=np.float64), -3, -1)
    z_t, u_t, v_t = splice_surface_wind(z_t, u_t, v_t, u10, v10)
    srh = srh01_bunkers(u_t, v_t, z_t)
    bwd = bwd06(u_t, v_t, z_t)
    lcl = lcl_height_m(t2, td2)
    return significant_tornado_parameter(cape, lcl, srh, bwd, cin)


def process_year(
    year: int,
    *,
    months: list[int] | None = None,
    force: bool = False,
    keep_raw: bool = False,
    cfg: StageBConfig | None = None,
) -> Path:
    cfg = cfg or StageBConfig()
    out_dir = cfg.narr_true_annual_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = narr_true_path(out_dir, year)
    if dest.is_file() and not force:
        return dest

    idx = conus_index()
    y0, y1 = int(idx["y0"]), int(idx["y1"])
    x0, x1 = int(idx["x0"]), int(idx["x1"])
    lat = np.asarray(idx["lat"])
    lon = np.asarray(idx["lon"])
    mask = np.asarray(idx["mask"]).astype(bool)
    z_sfc = load_surface_height(idx)

    hours = narr_year_hours(year)
    slices = month_time_slices(hours)
    want = set(months) if months else {m for m, _, _ in slices}

    ckpt = daily_checkpoint(out_dir, year)
    daily: dict[int, np.ndarray] = _load_daily(ckpt) if ckpt.is_file() and not force else {}
    done_months = months_already_in_daily(daily, hours) if daily else set()
    if daily:
        print(
            f"  NARR-true {year} checkpoint days={len(daily)} "
            f"skip_months={sorted(done_months)}",
            flush=True,
        )

    for month, i0, i1 in slices:
        if month not in want:
            continue
        if month in done_months:
            print(f"  NARR-true {year}-{month:02d} skip checkpoint", flush=True)
            continue
        t_month = time.time()
        print(f"  NARR-true {year}-{month:02d} monolevel", flush=True)
        fields = _fetch_month_mono(
            year, month, i0, i1, y0, y1, x0, x1, NARR_CACHE
        )
        n = min(i1 - i0, fields["cape"].shape[0])
        peak = 0.0
        print(f"  NARR-true {year}-{month:02d} 3D n={n}", flush=True)
        for t0, t1, u, v, hgt, raws in _iter_month_pres(
            year, month, n, y0, y1, x0, x1, NARR_CACHE, keep_raw=keep_raw
        ):
            try:
                stp = stp_from_narr_true(
                    fields["cape"][t0:t1],
                    fields["cin"][t0:t1],
                    fields["air"][t0:t1],
                    fields["dpt"][t0:t1],
                    fields["u10"][t0:t1],
                    fields["v10"][t0:t1],
                    u,
                    v,
                    hgt,
                    z_sfc,
                )
                stp, n_masked = sanitize_stp_slab(stp)
                if n_masked:
                    print(
                        f"    {year}-{month:02d} t={t0:03d}-{t1:03d} "
                        f"masked {n_masked} implausible cells",
                        flush=True,
                    )
                if not np.isfinite(stp).any():
                    print(
                        f"    {year}-{month:02d} t={t0:03d}-{t1:03d} "
                        "skip empty after mask",
                        flush=True,
                    )
                    continue
                peak = max(peak, float(np.nanmax(stp)))
                accumulate_daily_max(hours[i0 + t0 : i0 + t1], stp, daily)
                print(
                    f"    {year}-{month:02d} t={t0:03d}-{t1:03d} "
                    f"stp_max={float(np.nanmax(stp)):.2f}",
                    flush=True,
                )
            finally:
                if not keep_raw:
                    _unlink(raws)
        _save_daily(ckpt, daily)
        print(
            f"  NARR-true {year}-{month:02d} n={n} "
            f"stp_max={peak:.2f} s={time.time() - t_month:.0f}",
            flush=True,
        )

    if not daily:
        raise RuntimeError(f"no convective days accumulated for {year}")
    native = annual_sum_from_daily(daily, year)
    annual = bin_to_degree(native, lat, lon, mask)
    tag = "partial" if months else "full"
    if months and set(months) != set(range(1, 13)):
        dest = out_dir / f"narr_true_stp_{year}_m{min(months):02d}.npz"
    np.savez_compressed(
        dest,
        annual=annual,
        year=np.int32(year),
        source=np.array("NARR_PSL_true_layers"),
        srh=np.array("0-1 km AGL SRH, Bunkers RM"),
        bwd=np.array("10 m to 6 km AGL"),
        cin_mask=np.array("abs(CIN)>=50"),
        coverage=np.array(tag),
    )
    if dest.name == narr_true_path(out_dir, year).name and ckpt.is_file():
        ckpt.unlink()
    if not keep_raw:
        _unlink([NARR_CACHE / mono_filename(k, year) for k in MONO_KEYS])
    print(dest, flush=True)
    return dest


def months_already_in_daily(daily: dict[int, np.ndarray], hours: np.ndarray) -> set[int]:
    """Calendar months whose every convective-day id is already in the daily store.

    Partial months stay out. A mid-month crash does not skip the unfinished month.
    """
    if not daily:
        return set()
    have = set(daily.keys())
    done: set[int] = set()
    for month, i0, i1 in month_time_slices(hours):
        day_ids = {int(d) for d in convective_day_id(hours[i0:i1])}
        if day_ids and day_ids <= have:
            done.add(month)
    return done


def _ensure_http_mono(key: str, year: int, cache: Path) -> Path:
    dest = cache / mono_filename(key, year)
    if dest.is_file() and dest.stat().st_size >= MONO_HTTP_MIN_BYTES:
        return dest
    print(f"  HTTP {dest.name}", flush=True)
    return _http_download(_mono_http_url(key, year), dest)


def _read_mono_local(
    key: str, year: int, i0: int, i1: int, y0: int, y1: int, x0: int, x1: int, path: Path
) -> np.ndarray:
    ds = nc.Dataset(path)
    try:
        return _read_slab(
            ds.variables[_var_name(key)],
            (slice(i0, i1), slice(y0, y1), slice(x0, x1)),
        )
    finally:
        ds.close()


def _fetch_month_mono(
    year: int,
    month: int,
    i0: int,
    i1: int,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
    cache: Path,
) -> dict[str, np.ndarray]:
    out: dict[str, np.ndarray] = {}
    if not prefer_http():
        try:
            probe = _opendap(_mono_url("cape", year), retries=1)
            probe.close()
            for key in MONO_KEYS:
                k, arr = _fetch_one_mono(key, year, i0, i1, y0, y1, x0, x1)
                out[k] = arr
            if len(out) == len(MONO_KEYS):
                return out
        except Exception as exc:  # noqa: BLE001
            print(f"  OpenDAP monolevel failed ({exc}); HTTP year files", flush=True)
    else:
        print("  ALLEYFORGE_NARR_HTTP=1; HTTP year files", flush=True)

    cache.mkdir(parents=True, exist_ok=True)
    out = {}
    for key in MONO_KEYS:
        path = _ensure_http_mono(key, year, cache)
        out[key] = _read_mono_local(key, year, i0, i1, y0, y1, x0, x1, path)
    if len(out) != len(MONO_KEYS):
        raise RuntimeError(f"monolevel {year}-{month:02d} failed")
    return out


def _iter_month_pres(
    year: int,
    month: int,
    n_time: int,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
    cache: Path,
    keep_raw: bool,
):
    """Yield (t0, t1, u, v, hgt, raw_files) in 8-step chunks. OpenDAP, else HTTP."""
    cache.mkdir(parents=True, exist_ok=True)
    use_http = prefer_http()
    files: list[Path] = []
    k0 = k1 = nfile = -1
    if not use_http:
        try:
            probe = _opendap(
                f"{NARR_PRES_OPENDAP}/uwnd.{year}{month:02d}.nc", retries=1
            )
            try:
                k0, k1, _lev = _level_slice(probe)
                nfile = len(probe.dimensions["time"])
            finally:
                probe.close()
        except Exception as exc:  # noqa: BLE001
            print(f"  OpenDAP probe failed ({exc}); HTTP month files", flush=True)
            use_http = True
    else:
        print("  ALLEYFORGE_NARR_HTTP=1; HTTP month files", flush=True)

    if use_http:
        files = [_ensure_http_month(v, year, month, cache) for v in PRES_VARS]
        by_var = {p.name.split(".")[0]: p for p in files}
        ds = nc.Dataset(by_var["uwnd"])
        try:
            k0, k1, _lev = _level_slice(ds)
            nfile = len(ds.dimensions["time"])
        finally:
            ds.close()

    n = min(n_time, nfile)
    t = 0
    emitted_files = False
    while t < n:
        t1 = min(t + DAY_STEPS, n)
        try:
            if use_http:
                by_var = {p.name.split(".")[0]: p for p in files}
                chunk = []
                for var in PRES_VARS:
                    chunk.append(
                        _read_pres_chunk(
                            var, year, month, t, t1, k0, k1, y0, y1, x0, x1,
                            local=by_var[var],
                        )
                    )
            else:
                chunk = [
                    _read_pres_chunk(var, year, month, t, t1, k0, k1, y0, y1, x0, x1)
                    for var in PRES_VARS
                ]
        except Exception as exc:  # noqa: BLE001
            if use_http:
                raise
            print(f"  OpenDAP day {t}-{t1} failed ({exc}); HTTP month files", flush=True)
            use_http = True
            files = [_ensure_http_month(v, year, month, cache) for v in PRES_VARS]
            continue
        raws: list[Path] = []
        if use_http and not keep_raw and t1 >= n and not emitted_files:
            raws = list(files)
            emitted_files = True
        yield t, t1, chunk[0], chunk[1], chunk[2], raws
        t = t1
