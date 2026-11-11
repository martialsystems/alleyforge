"""Stage 0 STP Theil-Sen map and 95°W sign-pattern gate."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from convective_evt.config import OUTPUTS, YEAR_END, YEAR_START
from convective_evt.grid import axis, smooth_gaussian, west_east_masks
from convective_evt.narr_stp import load_or_build_cube
from convective_evt.theil_sen import meridian_means, slope_field


def run_stp(
    year0: int = YEAR_START,
    year1: int = YEAR_END,
    out_dir: Path = OUTPUTS,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    years, cube = load_or_build_cube(year0, year1, out_dir / "stp_annual")
    smooth = smooth_gaussian(np.where(np.isfinite(cube), cube, 0.0))
    slopes, pvals = slope_field(years, smooth)
    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    gate = meridian_means(slopes, west, east)
    np.savez(
        out_dir / "stp_slopes.npz",
        lons=glons,
        lats=glats,
        slopes=slopes,
        pvals=pvals,
        years=years,
        annual=cube,
    )
    # Regional sign check: southern/central Plains vs Mississippi Valley.
    lon2, lat2 = np.meshgrid(glons, glats)
    plains = west & (lat2 >= 30.0) & (lat2 <= 40.0)
    valley = east & (lat2 >= 30.0) & (lat2 <= 42.0)
    result = {
        "status": "ok",
        "source": "NARR_PSL",
        "year_start": int(year0),
        "year_end": int(year1),
        "srh": "NARR hlcy 0-3 km (proxy for SRH01)",
        "bwd": "10 m to 500 hPa (proxy for BWD06)",
        "cin_mask": "abs(CIN) >= 50 J kg-1",
        "formula": "STP=(SBCAPE/1500)*((2000-SBLCL)/1000)*(SRH/150)*(BWD/20)",
        "day_window": "12-12 UTC diurnal max, annual sum",
        **gate,
        "plains_mean_slope": float(np.nanmean(slopes[plains])),
        "valley_mean_slope": float(np.nanmean(slopes[valley])),
        "n_west_negative": int(np.sum(np.isfinite(slopes[west]) & (slopes[west] < 0))),
        "n_east_positive": int(np.sum(np.isfinite(slopes[east]) & (slopes[east] > 0))),
    }
    result["regional_sign"] = bool(
        result["plains_mean_slope"] < 0.0 and result["valley_mean_slope"] > 0.0
    )
    (out_dir / "stp_report.json").write_text(json.dumps(result, indent=2) + "\n")
    return result
