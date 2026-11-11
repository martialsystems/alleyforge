"""Fixed-layer significant tornado parameter (Gensini and Brooks 2018).

Gensini and Brooks write the Thompson et al. (2003) fixed-layer product

    STP = (SBCAPE / 1500) * ((2000 - SBLCL) / 1000) * (SRH01 / 150) * (BWD06 / 20)

and set STP to 0 where convective inhibition is stronger than 50 J kg^{-1}.
NARR stores CIN as a negative energy (their methods: mask when CIN < -50 J kg^{-1}).
Callers that pass CIN as a positive magnitude are also masked at 50 J kg^{-1}.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

CIN_LIMIT = 50.0  # J kg^{-1}
CAPE_SCALE = 1500.0
LCL_TOP_M = 2000.0
LCL_SCALE_M = 1000.0
SRH_SCALE = 150.0
BWD_SCALE = 20.0


def lcl_height_m(t_k: ArrayLike, td_k: ArrayLike) -> NDArray[np.float64]:
    """Surface-based LCL height (m) from temperature and dewpoint (K).

    Bolton (1980) LCL temperature, then a dry-adiabatic lift at 9.8 K km^{-1}.
    """
    t = np.asarray(t_k, dtype=np.float64)
    td = np.minimum(np.asarray(td_k, dtype=np.float64), t)
    ok = np.isfinite(t) & np.isfinite(td) & (td > 56.0) & (t > 56.0)
    tlcl = np.full(t.shape, np.nan, dtype=np.float64)
    t_ok = t[ok]
    td_ok = td[ok]
    tlcl[ok] = 1.0 / (1.0 / (td_ok - 56.0) + np.log(t_ok / td_ok) / 800.0) + 56.0
    z = (t - tlcl) / 0.0098
    return np.where(np.isfinite(z), np.maximum(z, 0.0), np.nan)


def cin_mask(cin: ArrayLike, limit: float = CIN_LIMIT) -> NDArray[np.bool_]:
    """True where |CIN| is at least ``limit`` J kg^{-1} (either sign convention)."""
    c = np.asarray(cin, dtype=np.float64)
    magnitude = np.where(c < 0.0, -c, c)
    return np.isfinite(c) & (magnitude >= limit)


def stp_factor_fields(
    sbcape: ArrayLike,
    sblcl_m: ArrayLike,
    srh01: ArrayLike,
    bwd06: ArrayLike,
    cin: ArrayLike,
    cin_limit: float = CIN_LIMIT,
) -> dict[str, NDArray[np.float64]]:
    """STP product and the four floored factors. CIN mask is 1 where STP is zeroed."""
    cape_t = np.maximum(np.asarray(sbcape, dtype=np.float64), 0.0) / CAPE_SCALE
    lcl_t = np.maximum(LCL_TOP_M - np.asarray(sblcl_m, dtype=np.float64), 0.0) / LCL_SCALE_M
    srh_t = np.maximum(np.asarray(srh01, dtype=np.float64), 0.0) / SRH_SCALE
    bwd_t = np.maximum(np.asarray(bwd06, dtype=np.float64), 0.0) / BWD_SCALE
    stp = cape_t * lcl_t * srh_t * bwd_t
    stp = np.where(np.isfinite(stp), np.maximum(stp, 0.0), 0.0)
    masked = cin_mask(cin, cin_limit)
    stp = np.where(masked, 0.0, stp)
    return {
        "cape": cape_t,
        "lcl": lcl_t,
        "srh": srh_t,
        "bwd": bwd_t,
        "cin_mask": masked.astype(np.float64),
        "stp": stp,
    }


def significant_tornado_parameter(
    sbcape: ArrayLike,
    sblcl_m: ArrayLike,
    srh01: ArrayLike,
    bwd06: ArrayLike,
    cin: ArrayLike,
    cin_limit: float = CIN_LIMIT,
) -> NDArray[np.float64]:
    """Vectorized fixed-layer STP. Terms are floored at zero; CIN mask zeros the product."""
    return stp_factor_fields(sbcape, sblcl_m, srh01, bwd06, cin, cin_limit)["stp"]


def bulk_wind_difference(
    u_bot: ArrayLike, v_bot: ArrayLike, u_top: ArrayLike, v_top: ArrayLike
) -> NDArray[np.float64]:
    """0-6 km bulk wind difference magnitude (m s^{-1})."""
    du = np.asarray(u_top, dtype=np.float64) - np.asarray(u_bot, dtype=np.float64)
    dv = np.asarray(v_top, dtype=np.float64) - np.asarray(v_bot, dtype=np.float64)
    return np.hypot(du, dv)
