"""1° CONUS grid and 1° Gaussian smoother (Gensini and Brooks)."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter

from convective_evt.config import (
    GAUSS_SIGMA_DEG,
    GRID_STEP,
    LAT_MAX,
    LAT_MIN,
    LON_MAX,
    LON_MIN,
    MERIDIAN,
)


def axis() -> tuple[np.ndarray, np.ndarray]:
    lons = np.arange(LON_MIN + GRID_STEP / 2.0, LON_MAX, GRID_STEP)
    lats = np.arange(LAT_MIN + GRID_STEP / 2.0, LAT_MAX, GRID_STEP)
    return lons, lats


def annual_counts(
    years: np.ndarray,
    lats: np.ndarray,
    lons: np.ndarray,
    year0: int,
    year1: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return (year_list, lon, lat) and counts shaped (n_year, n_lat, n_lon)."""
    glons, glats = axis()
    year_list = np.arange(year0, year1 + 1)
    n_y, n_lat, n_lon = len(year_list), len(glats), len(glons)
    counts = np.zeros((n_y, n_lat, n_lon), dtype=np.float64)
    lon_i = np.floor((lons - LON_MIN) / GRID_STEP).astype(np.int32)
    lat_i = np.floor((lats - LAT_MIN) / GRID_STEP).astype(np.int32)
    y_i = years - year0
    ok = (
        (y_i >= 0)
        & (y_i < n_y)
        & (lon_i >= 0)
        & (lon_i < n_lon)
        & (lat_i >= 0)
        & (lat_i < n_lat)
    )
    np.add.at(counts, (y_i[ok], lat_i[ok], lon_i[ok]), 1.0)
    return year_list, glons, glats, counts


def smooth_gaussian(counts: np.ndarray, sigma_deg: float = GAUSS_SIGMA_DEG) -> np.ndarray:
    sigma = sigma_deg / GRID_STEP
    out = np.empty_like(counts)
    for t in range(counts.shape[0]):
        out[t] = gaussian_filter(counts[t], sigma=sigma, mode="constant")
    return out


def west_east_masks(glons: np.ndarray, glats: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    lon2, lat2 = np.meshgrid(glons, glats)
    west = lon2 < MERIDIAN
    east = lon2 >= MERIDIAN
    return west, east
