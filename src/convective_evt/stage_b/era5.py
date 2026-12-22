# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""ERA5 annual STP cubes. CDS area-subset is the intended ingest.

ARCO zarr is public but chunked globally (~150 MB per hour per 3-D field).
A 1979-2017 3-hourly CONUS climatology cannot be pulled that way from a
laptop. Cubes written under outputs/stage_b/era5_stp_annual/ are the
offline contract.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from convective_evt.config import YEAR_END, YEAR_START
from convective_evt.grid import axis, smooth_gaussian, west_east_masks
from convective_evt.stage_b.config import ARCO_ZARR, StageBConfig
from convective_evt.stage_b.layers import (
    bwd06,
    height_agl_m,
    splice_surface_wind,
    srh01_bunkers,
)
from convective_evt.stp import lcl_height_m, significant_tornado_parameter, stp_factor_fields
from convective_evt.theil_sen import meridian_means, slope_field


def era5_annual_paths(year0: int, year1: int, directory: Path) -> list[Path]:
    return [directory / f"era5_stp_{y}.npz" for y in range(year0, year1 + 1)]


def load_era5_cube(year0: int, year1: int, directory: Path) -> tuple[np.ndarray, np.ndarray] | None:
    paths = era5_annual_paths(year0, year1, directory)
    if not all(p.is_file() for p in paths):
        return None
    years = np.arange(year0, year1 + 1)
    slabs = [np.load(p)["annual"] for p in paths]
    return years, np.stack(slabs, axis=0)


def cds_configured() -> bool:
    from convective_evt.stage_b.era5_cds import cds_configured as _cfg

    return _cfg()


def arco_open():
    """Open the public ARCO ERA5 store. Caller must have gcsfs+zarr."""
    import xarray as xr

    return xr.open_zarr(ARCO_ZARR, chunks=None, storage_options={"token": "anon"})


def _era5_srh_bwd_lcl(
    t2: np.ndarray,
    td2: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    z: np.ndarray,
    z_sfc: np.ndarray,
    u10: np.ndarray | None = None,
    v10: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    z_agl = height_agl_m(z, z_sfc)
    z_agl_t = np.moveaxis(z_agl, 0, -1)
    u_t = np.moveaxis(np.asarray(u, dtype=np.float64), 0, -1)
    v_t = np.moveaxis(np.asarray(v, dtype=np.float64), 0, -1)
    if u10 is not None and v10 is not None:
        z_agl_t, u_t, v_t = splice_surface_wind(z_agl_t, u_t, v_t, u10, v10)
    srh = srh01_bunkers(u_t, v_t, z_agl_t)
    bwd = bwd06(u_t, v_t, z_agl_t)
    lcl = lcl_height_m(t2, td2)
    return srh, bwd, lcl


def stp_from_era5_slice(
    cape: np.ndarray,
    cin: np.ndarray,
    t2: np.ndarray,
    td2: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    z: np.ndarray,
    z_sfc: np.ndarray,
    u10: np.ndarray | None = None,
    v10: np.ndarray | None = None,
) -> np.ndarray:
    """One time: fields on (lat, lon) and winds on (level, lat, lon)."""
    srh, bwd, lcl = _era5_srh_bwd_lcl(t2, td2, u, v, z, z_sfc, u10, v10)
    return significant_tornado_parameter(cape, lcl, srh, bwd, cin)


def era5_factor_slice(
    cape: np.ndarray,
    cin: np.ndarray,
    t2: np.ndarray,
    td2: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    z: np.ndarray,
    z_sfc: np.ndarray,
    u10: np.ndarray | None = None,
    v10: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Unmasked STP slots plus CIN-masked product. Same daily-max recipe as proxy."""
    srh, bwd, lcl = _era5_srh_bwd_lcl(t2, td2, u, v, z, z_sfc, u10, v10)
    return stp_factor_fields(cape, lcl, srh, bwd, cin)


def theil_sen_from_cube(years: np.ndarray, cube: np.ndarray) -> dict:
    smooth = smooth_gaussian(np.where(np.isfinite(cube), cube, 0.0))
    slopes, pvals = slope_field(years, smooth)
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    gate = meridian_means(slopes, west, east)
    lon2, lat2 = np.meshgrid(glons, glats)
    plains = west & (lat2 >= 30.0) & (lat2 <= 40.0)
    valley = east & (lat2 >= 30.0) & (lat2 <= 42.0)
    return {
        "west_mean_slope": gate["west_mean_slope"],
        "east_mean_slope": gate["east_mean_slope"],
        "east_minus_west": gate["east_minus_west"],
        "sign_pattern": gate["sign_pattern"],
        "eastward_contrast": gate["eastward_contrast"],
        "plains_mean_slope": float(np.nanmean(slopes[plains])),
        "valley_mean_slope": float(np.nanmean(slopes[valley])),
        "slopes": slopes,
        "pvals": pvals,
        "lons": glons,
        "lats": glats,
    }


def describe_source(cfg: StageBConfig) -> dict:
    cube = load_era5_cube(cfg.year_start, cfg.year_end, cfg.era5_annual_dir)
    if cube is not None:
        return {
            "env_source": "ERA5_true_layers",
            "srh": "0-1 km AGL SRH, Bunkers right-mover",
            "bwd": "10 m to 6 km AGL bulk wind",
            "have_era5_cube": True,
        }
    return {
        "env_source": "NARR_proxy_pending_ERA5",
        "srh": "NARR hlcy 0-3 km (proxy). ERA5 SRH01 not on disk.",
        "bwd": "10 m to 500 hPa (proxy). ERA5 BWD06 not on disk.",
        "have_era5_cube": False,
        "cds_configured": cds_configured(),
        "note": "Place era5_stp_YYYY.npz under outputs/stage_b/era5_stp_annual/ or run scripts/fetch_era5_cds.py with a CDS key.",
    }
