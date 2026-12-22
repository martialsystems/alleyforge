# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Kansas vs Arkansas-Louisiana residual: reports minus environment.

This is a diagnostic channel. It is not a tornado-count forecast and is not
attributed to greenhouse forcing.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from convective_evt.grid import axis
from convective_evt.stage_b.config import AR_LA, KANSAS


def box_mask(box: dict, glons: np.ndarray | None = None, glats: np.ndarray | None = None) -> np.ndarray:
    if glons is None or glats is None:
        glons, glats = axis()
    lon2, lat2 = np.meshgrid(glons, glats)
    lat0, lat1 = box["lat"]
    lon0, lon1 = box["lon"]
    return (lat2 >= lat0) & (lat2 <= lat1) & (lon2 >= lon0) & (lon2 <= lon1)


def box_mean(field: np.ndarray, mask: np.ndarray) -> float:
    vals = field[mask]
    vals = vals[np.isfinite(vals)]
    if vals.size == 0:
        return float("nan")
    return float(np.mean(vals))


def residual_channel(
    env_slopes: np.ndarray,
    report_slopes: np.ndarray,
    glons: np.ndarray | None = None,
    glats: np.ndarray | None = None,
) -> dict[str, Any]:
    """Report-minus-environment Theil-Sen means in the two disagreement boxes."""
    if glons is None or glats is None:
        glons, glats = axis()
    residual = report_slopes - env_slopes
    out: dict[str, Any] = {
        "objects": "reports minus environment slopes",
        "not_tornado_counts": True,
        "not_attribution": True,
        "residual_field_mean": float(np.nanmean(residual)),
    }
    for box in (KANSAS, AR_LA):
        m = box_mask(box, glons, glats)
        rec = {
            "lat": list(box["lat"]),
            "lon": list(box["lon"]),
            "env_slope": box_mean(env_slopes, m),
            "report_slope": box_mean(report_slopes, m),
            "residual": box_mean(residual, m),
            "n_cells": int(np.count_nonzero(m)),
        }
        out[box["name"]] = rec
    ks = out["kansas"]
    ar = out["ar_la"]
    # The paper's visible disagreement: Kansas reports up while env is down or flatter.
    out["kansas_disagreement"] = bool(
        np.isfinite(ks["report_slope"])
        and np.isfinite(ks["env_slope"])
        and ks["report_slope"] > ks["env_slope"]
    )
    out["ar_la_both_positive"] = bool(
        np.isfinite(ar["report_slope"])
        and np.isfinite(ar["env_slope"])
        and ar["report_slope"] > 0.0
        and ar["env_slope"] > 0.0
    )
    out["channel_visible"] = bool(out["kansas_disagreement"])
    return out
