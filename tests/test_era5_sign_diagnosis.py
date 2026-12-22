# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""ERA5 95W miss is a trend miss on a matching climatology, not a flipped grid."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from convective_evt.config import YEAR_END, YEAR_START
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5 import load_era5_cube
from convective_evt.stage_b.era5_sign import diagnose


def _have_cubes() -> bool:
    cfg = StageBConfig()
    freeze = ROOT / "logs" / "stage0" / "freeze" / "stp_slopes.npz"
    return load_era5_cube(YEAR_START, YEAR_END, cfg.era5_annual_dir) is not None and freeze.is_file()


@pytest.mark.skipif(not _have_cubes(), reason="ERA5 or frozen NARR annual cube not on disk")
def test_era5_climatology_matches_proxy_trends_do_not() -> None:
    report = diagnose()
    checks = report["checks"]
    assert report["era5"]["sign_pattern"] is False
    assert report["narr_proxy"]["sign_pattern"] is True
    assert checks["climatology_spatial_corr"] > 0.7
    assert checks["slope_spatial_corr"] < 0.3
    assert checks["scaled_era5_sign_pattern"] is False
    assert checks["lon_flip_sign_pattern"] is False
    assert checks["lat_flip_sign_pattern"] is False
    assert 0.08 < checks["mean_ratio_era5_over_proxy"] < 0.18
    jan = checks["january_1979_fraction_of_annual"]
    if jan is not None:
        assert 0.03 < jan < 0.12
    assert report["era5"]["east_mean"] > report["era5"]["west_mean"]
    assert report["narr_proxy"]["east_mean"] > report["narr_proxy"]["west_mean"]
    assert "hlcy" in report["finding"]
    assert "95W" in report["finding"] or "95W" in json.dumps(report)


def test_diagnose_refuses_shape_mismatch(tmp_path: Path) -> None:
    from convective_evt.stage_b import era5_sign as mod

    fake = np.zeros((2, 3, 4))
    monkey_era5 = (np.array([1979, 1980]), fake)

    def _load(*_a, **_k):
        return monkey_era5

    orig_load = mod.load_era5_cube
    orig_proxy = mod.load_narr_proxy_annual
    mod.load_era5_cube = _load  # type: ignore[assignment]
    mod.load_narr_proxy_annual = lambda *_a, **_k: np.zeros((2, 3, 5))  # type: ignore[assignment]
    try:
        with pytest.raises(ValueError, match="shape mismatch"):
            diagnose()
    finally:
        mod.load_era5_cube = orig_load  # type: ignore[assignment]
        mod.load_narr_proxy_annual = orig_proxy  # type: ignore[assignment]
    del tmp_path
