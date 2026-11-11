"""Offline NARR helpers: 12-12 UTC day keys and 1° remesh."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.grid import axis
from convective_evt.narr_stp import (
    IMPLAUSIBLE_STP_MAX,
    accumulate_daily_max,
    annual_sum_from_daily,
    bin_to_degree,
    convective_day_id,
    convective_day_year,
    jan1_pre12_slice,
    month_time_slices,
    narr_year_hours,
    sanitize_stp_slab,
    stp_max_plausible,
)


def test_convective_day_breaks_at_12_utc() -> None:
    # 11 UTC and 12 UTC on 1979-01-02 (hours since 1800-01-01).
    jan2_00 = 1569096.0  # 1979-01-02 00:00; 1569072 is 1979-01-01 00:00
    hours = np.array([jan2_00 + 9, jan2_00 + 12, jan2_00 + 15], dtype=np.float64)
    days = convective_day_id(hours)
    assert days[0] != days[1]
    assert days[1] == days[2]


def test_convective_day_year_matches_12z_start() -> None:
    # 1979-01-01 00 UTC is still the previous convective day (1978-12-31 12Z).
    jan1_00 = 1569072.0
    hours = np.array([jan1_00, jan1_00 + 12.0])
    years = convective_day_year(convective_day_id(hours))
    assert int(years[0]) == 1978
    assert int(years[1]) == 1979


def test_narr_year_hours_is_regular_3hourly() -> None:
    h = narr_year_hours(1979)
    assert h[0] == 1569072.0
    assert len(h) == 365 * 8
    assert h[1] - h[0] == 3.0
    leap = narr_year_hours(1980)
    assert len(leap) == 366 * 8
    assert len(narr_year_hours(2003)) == 365 * 8
    months = [m for m, _, _ in month_time_slices(narr_year_hours(2003))]
    assert months == list(range(1, 13))


def test_month_slices_cover_year() -> None:
    # 3-hourly 1979 (non-leap): 365 * 8 = 2920.
    hours = 1569072.0 + 3.0 * np.arange(2920)
    slices = month_time_slices(hours)
    months = [m for m, _, _ in slices]
    assert months == list(range(1, 13))
    assert slices[0][1] == 0
    assert slices[-1][2] == 2920


def test_daily_max_then_annual_sum() -> None:
    # Two times on one convective day, one time on the next; both in 1979.
    jan1_12 = 1569072.0 + 12.0
    hours = np.array([jan1_12, jan1_12 + 3.0, jan1_12 + 24.0])
    a = np.array([[1.0, 2.0]])
    b = np.array([[3.0, 0.5]])
    c = np.array([[4.0, 4.0]])
    stp = np.stack([a, b, c], axis=0)
    store: dict[int, np.ndarray] = {}
    accumulate_daily_max(hours, stp, store)
    assert len(store) == 2
    first = store[int(convective_day_id(hours[:1])[0])]
    np.testing.assert_allclose(first, [[3.0, 2.0]])
    annual = annual_sum_from_daily(store, 1979)
    np.testing.assert_allclose(annual, [[7.0, 6.0]])


def test_corrupt_slab_peak_is_rejected() -> None:
    assert IMPLAUSIBLE_STP_MAX == 80.0
    assert stp_max_plausible(np.array([[0.0, 19.7]]))
    assert not stp_max_plausible(np.array([[0.0, 165.9]]))


def test_sanitize_masks_fill_cells_keeps_the_rest() -> None:
    raw = np.array([[1.2, 1.41e76], [0.4, np.nan]])
    cleaned, n_masked = sanitize_stp_slab(raw)
    assert n_masked == 1
    np.testing.assert_allclose(cleaned[0, 0], 1.2)
    np.testing.assert_allclose(cleaned[1, 0], 0.4)
    assert not np.isfinite(cleaned[0, 1])
    assert stp_max_plausible(cleaned)


def test_daily_max_does_not_poison_with_nan() -> None:
    jan1_12 = 1569072.0 + 12.0
    hours = np.array([jan1_12, jan1_12 + 3.0])
    a = np.array([[np.nan, 2.0]])
    b = np.array([[3.0, np.nan]])
    store: dict[int, np.ndarray] = {}
    accumulate_daily_max(hours, np.stack([a, b], axis=0), store)
    first = store[int(convective_day_id(hours[:1])[0])]
    np.testing.assert_allclose(first, [[3.0, 2.0]])


def test_jan1_pre12_slice_covers_00_to_09() -> None:
    # 1980-01-01 00, 03, 06, 09, 12 UTC (hours since 1800-01-01).
    jan1_00 = 1577832.0  # 1980-01-01 00:00
    hours = jan1_00 + np.array([0.0, 3.0, 6.0, 9.0, 12.0])
    sl = jan1_pre12_slice(hours, 1980)
    assert sl == (0, 4)
    # Those four hours belong to the prior convective day (1979-12-31 12Z).
    years = convective_day_year(convective_day_id(hours[:4]))
    assert set(int(y) for y in years) == {1979}


def test_bin_to_degree_means_native_points() -> None:
    glons, glats = axis()
    lat = np.array([[glats[0], glats[0]], [glats[1], glats[1]]])
    lon = np.array([[glons[0], glons[1]], [glons[0], glons[1]]])
    values = np.array([[2.0, 4.0], [6.0, 8.0]])
    mask = np.ones_like(values, dtype=bool)
    out = bin_to_degree(values, lat, lon, mask)
    assert np.isclose(out[0, 0], 2.0)
    assert np.isclose(out[0, 1], 4.0)
    assert np.isclose(out[1, 0], 6.0)
    assert np.isclose(out[1, 1], 8.0)
