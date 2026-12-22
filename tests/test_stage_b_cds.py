# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""CDS request shapes and month-reduce-delete path (no live retrieve)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5_cds import (
    PRESSURE_LEVELS,
    accumulate_month,
    annual_from_daily,
    convective_day_dates,
    month_day_chunks,
    pl_request,
    process_year,
    sl_request,
)


def test_requests_are_conus_3hourly_area_subset() -> None:
    sl = sl_request(1979, 6)
    pl = pl_request(1979, 6)
    assert sl["area"][0] == 48.0
    assert sl["area"][1] == -110.0
    assert sl["area"][2] == 28.0
    assert sl["area"][3] == -80.0
    assert sl["time"][0] == "00:00"
    assert sl["time"][-1] == "21:00"
    assert len(sl["time"]) == 8
    assert "convective_available_potential_energy" in sl["variable"]
    assert "convective_inhibition" in sl["variable"]
    assert "pressure_level" not in sl
    assert pl["pressure_level"][0] == "1000"
    assert pl["pressure_level"][-1] == "450"
    assert "u_component_of_wind" in pl["variable"]
    assert len(PRESSURE_LEVELS) == 17
    week = pl_request(1979, 1, ["01", "02", "03", "04", "05", "06", "07"])
    assert week["day"] == ["01", "02", "03", "04", "05", "06", "07"]
    jan = month_day_chunks(1979, 1)
    assert jan[0] == ["01", "02", "03", "04", "05", "06", "07"]
    assert jan[-1] == ["29", "30", "31"]


def test_fetch_without_key_exits_3(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import subprocess

    monkeypatch.setenv("CDSAPI_RC", str(tmp_path / "missing"))
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fetch_era5_cds.py"), "--year", "1979"],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 3


def test_dry_run_exits_0() -> None:
    import subprocess

    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fetch_era5_cds.py"), "--dry-run", "--year", "1979"],
        cwd=str(ROOT),
        check=False,
        capture_output=True,
        text=True,
    )
    assert r.returncode == 0
    assert "reanalysis-era5-pressure-levels" in r.stdout


def _toy_month(path_sl: Path, path_pl: Path, year: int = 1979, month: int = 6) -> None:
    times = np.arange(
        np.datetime64(f"{year}-{month:02d}-01T00"),
        np.datetime64(f"{year}-{month:02d}-03T00"),
        np.timedelta64(3, "h"),
    )
    lat = np.array([40.0, 39.75, 39.5])
    lon = np.array([-100.0, -99.75, -99.5])
    lev = np.array([1000.0, 850.0, 500.0])
    nt, nlat, nlon, nlev = times.size, lat.size, lon.size, lev.size
    rng = np.random.default_rng(0)
    sl = xr.Dataset(
        {
            "cape": (("valid_time", "latitude", "longitude"), 1500.0 + rng.random((nt, nlat, nlon))),
            "cin": (("valid_time", "latitude", "longitude"), -10.0 * np.ones((nt, nlat, nlon))),
            "t2m": (("valid_time", "latitude", "longitude"), 295.0 * np.ones((nt, nlat, nlon))),
            "d2m": (("valid_time", "latitude", "longitude"), 285.0 * np.ones((nt, nlat, nlon))),
            "z": (("valid_time", "latitude", "longitude"), 3000.0 * np.ones((nt, nlat, nlon))),
            "u10": (("valid_time", "latitude", "longitude"), np.zeros((nt, nlat, nlon))),
            "v10": (("valid_time", "latitude", "longitude"), np.zeros((nt, nlat, nlon))),
        },
        coords={"valid_time": times, "latitude": lat, "longitude": lon},
    )
    z3 = np.zeros((nt, nlev, nlat, nlon))
    z3[:, 0] = 3000.0
    z3[:, 1] = 3000.0 + 1500.0 * 9.80665
    z3[:, 2] = 3000.0 + 6500.0 * 9.80665
    u3 = np.zeros((nt, nlev, nlat, nlon))
    u3[:, 2] = 20.0
    pl = xr.Dataset(
        {
            "u": (("valid_time", "pressure_level", "latitude", "longitude"), u3),
            "v": (("valid_time", "pressure_level", "latitude", "longitude"), np.zeros_like(u3)),
            "z": (("valid_time", "pressure_level", "latitude", "longitude"), z3),
        },
        coords={
            "valid_time": times,
            "pressure_level": lev,
            "latitude": lat,
            "longitude": lon,
        },
    )
    sl.to_netcdf(path_sl)
    pl.to_netcdf(path_pl)


def test_sl_month_pl_week_time_align(tmp_path: Path) -> None:
    sl = tmp_path / "era5_sl_1979_06.nc"
    pl = tmp_path / "era5_pl_1979_06_01-02.nc"
    _toy_month(sl, pl, year=1979, month=6)
    # Rebuild PL as only the first 8 times (one day).
    with xr.open_dataset(pl) as full:
        short = full.isel(valid_time=slice(0, 8)).load()
    tmp = pl.with_suffix(".short.nc")
    short.to_netcdf(tmp)
    tmp.replace(pl)
    store: dict = {}
    n = accumulate_month(sl, pl, store)
    assert n == 8
    assert store


def test_month_reduce_then_raw_deleted(tmp_path: Path) -> None:
    sl = tmp_path / "era5_sl_1979_06.nc"
    pl = tmp_path / "era5_pl_1979_06.nc"
    _toy_month(sl, pl)
    store: dict = {}
    n = accumulate_month(sl, pl, store)
    assert n == 16
    assert store
    annual = annual_from_daily(store, 1979)
    assert annual.shape == (3, 3)
    assert np.isfinite(annual).any()
    cfg = StageBConfig(
        cds_cache=tmp_path,
        era5_annual_dir=tmp_path / "out",
        term_split_dir=tmp_path / "terms",
    )
    dest = process_year(1979, months=[6], cfg=cfg, retrieve=False, keep_raw=False)
    assert dest.is_file()
    cube = np.load(dest)["annual"]
    assert cube.shape[0] == 20  # 1° CONUS lats
    assert not sl.exists()
    assert not pl.exists()
    from convective_evt.stage_b.term_split import TERM_NAMES, term_annual_path

    for name in TERM_NAMES:
        p = term_annual_path(cfg.term_split_dir, "era5", name, 1979)
        assert p.is_file(), p
        assert np.load(p)["annual"].shape[0] == 20


def test_convective_day_splits_at_12_utc() -> None:
    t = np.array(
        [
            np.datetime64("1979-06-01T09"),
            np.datetime64("1979-06-01T12"),
            np.datetime64("1979-06-02T11"),
        ]
    )
    d = convective_day_dates(t)
    assert d[0] == np.datetime64("1979-05-31")
    assert d[1] == np.datetime64("1979-06-01")
    assert d[2] == np.datetime64("1979-06-01")
