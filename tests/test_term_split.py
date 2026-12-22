# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Term-split Theil-Sen is documentation, not a new gate."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from convective_evt.stage_b.era5 import theil_sen_from_cube
from convective_evt.stage_b.term_split import dipole_slots, term_gate
from convective_evt.narr_stp import accumulate_daily_max, convective_day_id
from convective_evt.stp import LCL_SCALE_M, LCL_TOP_M, significant_tornado_parameter, stp_factor_fields


def test_lcl_slot_is_the_stp_factor_not_raw_height() -> None:
    assert LCL_TOP_M == 2000.0
    assert LCL_SCALE_M == 1000.0
    fac = stp_factor_fields(
        np.array([[1500.0]]),
        np.array([[1000.0]]),
        np.array([[150.0]]),
        np.array([[20.0]]),
        np.array([[0.0]]),
    )
    np.testing.assert_allclose(fac["lcl"], [[1.0]])
    low = stp_factor_fields(
        np.array([[1500.0]]),
        np.array([[500.0]]),
        np.array([[150.0]]),
        np.array([[20.0]]),
        np.array([[0.0]]),
    )
    high = stp_factor_fields(
        np.array([[1500.0]]),
        np.array([[1500.0]]),
        np.array([[150.0]]),
        np.array([[20.0]]),
        np.array([[0.0]]),
    )
    assert float(low["lcl"].ravel()[0]) > float(high["lcl"].ravel()[0])


def test_daily_max_is_per_factor_not_annual_product() -> None:
    # Two 3-hourly times on one 12Z convective day.
    jan1_12 = 1569072.0 + 12.0
    hours = np.array([jan1_12, jan1_12 + 3.0])
    cape = np.stack([np.array([[0.4]]), np.array([[0.9]])], axis=0)
    store: dict[int, np.ndarray] = {}
    accumulate_daily_max(hours, cape, store)
    key = int(convective_day_id(hours[:1])[0])
    np.testing.assert_allclose(store[key], [[0.9]])
    assert len(store) == 1


def test_recipe_locked_in_report() -> None:
    from convective_evt.stage_b.term_split import RECIPE, write_report

    rec = write_report()
    assert rec["recipe"]["lcl"].startswith("(2000-SBLCL)/1000")
    assert "daily max of each factor" in rec["recipe"]["accumulation"]
    assert "not the factors of the annual-max STP product" in rec["recipe"]["accumulation"]
    assert rec["recipe"]["cin_mask"].startswith("zeros the STP product at |CIN|>=50")
    assert "unmasked factor slopes can look cleaner" in rec["recipe"]["unmasked_slopes"]
    assert "CIN-masked product" in rec["recipe"]["unmasked_slopes"]
    assert rec["not_a_gate"] is True
    assert RECIPE["not_a_gate"] is True


def test_stp_factors_rebuild_the_product() -> None:
    cape = np.array([[1500.0]])
    lcl = np.array([[1000.0]])
    srh = np.array([[150.0]])
    bwd = np.array([[20.0]])
    cin = np.array([[-10.0]])
    fac = stp_factor_fields(cape, lcl, srh, bwd, cin)
    np.testing.assert_allclose(fac["stp"], [[1.0]])
    np.testing.assert_allclose(
        significant_tornado_parameter(cape, lcl, srh, bwd, cin), fac["stp"]
    )
    masked = stp_factor_fields(cape, lcl, srh, bwd, np.array([[-80.0]]))
    assert float(masked["stp"].ravel()[0]) == 0.0
    assert float(masked["cin_mask"].ravel()[0]) == 1.0


def test_dipole_lives_in_srh_slot_not_cape() -> None:
    years = np.arange(1979, 1979 + 8)
    n_lat, n_lon = 20, 30  # Stage 0 1° axis; west is lon < 95W (first 15 cells)
    n_t = len(years)
    cape = np.ones((n_t, n_lat, n_lon))
    srh = np.ones((n_t, n_lat, n_lon))
    for i, y in enumerate(years):
        srh[i, :, :15] = 1.0 - 0.05 * (y - 1979)
        srh[i, :, 15:] = 1.0 + 0.05 * (y - 1979)
    rec_cape = term_gate(years, cape)
    rec_srh = term_gate(years, srh)
    assert rec_cape["sign_pattern"] is False
    assert rec_srh["sign_pattern"] is True
    assert dipole_slots({"terms": {"cape": rec_cape, "srh": rec_srh}}) == ["srh"]
    ts = theil_sen_from_cube(years, srh)
    assert ts["sign_pattern"] is True


def test_proxy_1979_2017_dipole_is_cape_and_lcl() -> None:
    from convective_evt.stage_b.term_split import summarize_source

    out = ROOT / "outputs" / "stage_b" / "term_split"
    if not (out / "proxy_cape_1979.npz").is_file() or not (out / "proxy_cape_2017.npz").is_file():
        import pytest

        pytest.skip("proxy term cubes 1979-2017 not on disk")
    rec = summarize_source(out, "proxy")
    assert rec["complete"] is True
    assert rec["terms"]["cape"]["sign_pattern"] is True
    assert rec["terms"]["lcl"]["sign_pattern"] is True
    assert rec["terms"]["srh"]["sign_pattern"] is False
    assert rec["terms"]["bwd"]["sign_pattern"] is False
    from convective_evt.stage_b.term_split import dipole_slots

    assert dipole_slots(rec) == ["cape", "lcl"]
