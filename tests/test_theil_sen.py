"""Theil-Sen meridian gate on a manufactured eastward shift."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.grid import axis, west_east_masks
from convective_evt.theil_sen import meridian_means, slope_field


def test_manufactured_eastward_shift_passes_gate() -> None:
    glons, glats = axis()
    years = np.arange(1979, 2018)
    n_y, n_lat, n_lon = len(years), len(glats), len(glons)
    lon2, _ = np.meshgrid(glons, glats)
    series = np.zeros((n_y, n_lat, n_lon))
    t = (years - years[0]).reshape(-1, 1, 1)
    # West declines, east rises.
    series += np.where(lon2 < -95.0, 10.0 - 0.15 * t, 2.0 + 0.12 * t)
    slopes, _ = slope_field(years, series)
    west, east = west_east_masks(glons, glats)
    gate = meridian_means(slopes, west, east)
    assert gate["west_mean_slope"] < 0
    assert gate["east_mean_slope"] > 0
    assert gate["sign_pattern"]
    assert gate["eastward_contrast"]


def test_flat_field_fails_gate() -> None:
    glons, glats = axis()
    years = np.arange(1979, 2018)
    series = np.ones((len(years), len(glats), len(glons)))
    slopes, _ = slope_field(years, series)
    west, east = west_east_masks(glons, glats)
    gate = meridian_means(slopes, west, east)
    assert not gate["sign_pattern"]
