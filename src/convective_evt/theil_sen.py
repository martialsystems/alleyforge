"""Per-cell Theil-Sen slopes and the east-of-95W sign gate."""

from __future__ import annotations

import numpy as np
from scipy.stats import kendalltau, theilslopes


def slope_field(years: np.ndarray, series: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Theil-Sen slope and Kendall p-value. series is (n_year, n_lat, n_lon)."""
    _, n_lat, n_lon = series.shape
    slopes = np.full((n_lat, n_lon), np.nan)
    pvals = np.full((n_lat, n_lon), np.nan)
    x = years.astype(np.float64)
    for i in range(n_lat):
        for j in range(n_lon):
            y = series[:, i, j]
            if np.all(y == 0):
                continue
            slopes[i, j] = theilslopes(y, x).slope
            pvals[i, j] = kendalltau(x, y).pvalue
    return slopes, pvals


def meridian_means(
    slopes: np.ndarray, west: np.ndarray, east: np.ndarray
) -> dict[str, float]:
    west_m = float(np.nanmean(slopes[west]))
    east_m = float(np.nanmean(slopes[east]))
    return {
        "west_mean_slope": west_m,
        "east_mean_slope": east_m,
        "east_minus_west": east_m - west_m,
        "sign_pattern": bool(west_m < 0.0 and east_m > 0.0),
        "eastward_contrast": bool(east_m > west_m),
    }
