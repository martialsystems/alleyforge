"""Algebraic STP, LCL, and CIN-mask paths."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.stp import (
    CIN_LIMIT,
    bulk_wind_difference,
    cin_mask,
    lcl_height_m,
    significant_tornado_parameter,
)


def test_textbook_stp_is_one() -> None:
    stp = significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=0.0)
    assert np.isclose(stp, 1.0)


def test_cin_negative_convention_masks() -> None:
    raw = significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=0.0)
    masked = significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=-80.0)
    edge = significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=-50.0)
    below = significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=-49.0)
    assert raw == 1.0
    assert masked == 0.0
    assert edge == 0.0
    assert below == 1.0


def test_cin_positive_magnitude_masks() -> None:
    assert significant_tornado_parameter(1500.0, 1000.0, 150.0, 20.0, cin=80.0) == 0.0
    assert cin_mask(np.array([-80.0, 80.0, -10.0, 10.0, np.nan])).tolist() == [
        True,
        True,
        False,
        False,
        False,
    ]
    assert CIN_LIMIT == 50.0


def test_lcl_above_2000_m_zeros_stp() -> None:
    stp = significant_tornado_parameter(3000.0, 2500.0, 200.0, 25.0, cin=0.0)
    assert stp == 0.0


def test_negative_ingredients_do_not_produce_stp() -> None:
    stp = significant_tornado_parameter(-100.0, 1000.0, -20.0, 20.0, cin=0.0)
    assert stp == 0.0


def test_lcl_height_increases_as_dewpoint_depression_grows() -> None:
    moist = lcl_height_m(300.0, 299.0)
    dry = lcl_height_m(300.0, 280.0)
    assert moist < 200.0
    assert dry > moist
    assert dry > 1500.0


def test_bulk_wind_difference() -> None:
    bwd = bulk_wind_difference(5.0, 0.0, 25.0, 0.0)
    assert np.isclose(bwd, 20.0)


def test_vectorized_shape() -> None:
    cape = np.array([[1500.0, 0.0], [1500.0, 1500.0]])
    lcl = np.array([[1000.0, 1000.0], [1000.0, 1000.0]])
    srh = np.array([[150.0, 150.0], [150.0, 150.0]])
    bwd = np.array([[20.0, 20.0], [20.0, 20.0]])
    cin = np.array([[0.0, 0.0], [-80.0, 0.0]])
    stp = significant_tornado_parameter(cape, lcl, srh, bwd, cin)
    assert stp.shape == (2, 2)
    np.testing.assert_allclose(stp, [[1.0, 0.0], [0.0, 1.0]])
