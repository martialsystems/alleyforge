# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""True 0-1 km SRH and 0-6 km bulk wind from AGL-interpolated wind profiles.

Gensini and Brooks interpolate isobaric winds to height AGL. This is that
step. It is not the NARR hlcy / 500 hPa proxy.
"""

from __future__ import annotations

import numpy as np

from convective_evt.stage_b.config import G
from convective_evt.stp import bulk_wind_difference

BUNKERS_DEV = 7.5  # m s^{-1}, Bunkers et al. 2000 right-mover


def height_agl_m(geopotential: np.ndarray, surface_geopotential: np.ndarray) -> np.ndarray:
    """Geometric height above ground (m) from geopotential (m² s⁻²). ERA5 `z`."""
    z = np.asarray(geopotential, dtype=np.float64) / G
    z0 = np.asarray(surface_geopotential, dtype=np.float64) / G
    return z - z0


def height_agl_gpm(height_m: np.ndarray, surface_height_m: np.ndarray) -> np.ndarray:
    """AGL (m) from geopotential height already in meters. NARR `hgt`."""
    return np.asarray(height_m, dtype=np.float64) - np.asarray(surface_height_m, dtype=np.float64)


def splice_surface_wind(
    z_agl: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    u10: np.ndarray,
    v10: np.ndarray,
    z10: float = 10.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Prepend the 10 m wind so 10 m / 0-1 km layers are not nearest-level holds.

    Isobaric NARR levels sit tens to hundreds of metres AGL. `np.interp` would
    otherwise hold the lowest above-ground wind down to 10 m.
    """
    z = np.asarray(z_agl, dtype=np.float64)
    lead = z.shape[:-1]
    z10a = np.full((*lead, 1), float(z10), dtype=np.float64)
    u10a = np.asarray(u10, dtype=np.float64)[..., None]
    v10a = np.asarray(v10, dtype=np.float64)[..., None]
    return (
        np.concatenate([z10a, z], axis=-1),
        np.concatenate([u10a, np.asarray(u, dtype=np.float64)], axis=-1),
        np.concatenate([v10a, np.asarray(v, dtype=np.float64)], axis=-1),
    )


def interpolate_wind_to_agl(
    z_agl: np.ndarray,
    u: np.ndarray,
    v: np.ndarray,
    targets: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Linear interpolate u,v onto target AGL heights.

    z_agl, u, v are (..., nlev) with z increasing upward. targets is (n_tgt,).
    Levels below ground are ignored. Extrapolates with the nearest valid level.
    """
    z = np.asarray(z_agl, dtype=np.float64)
    uu = np.asarray(u, dtype=np.float64)
    vv = np.asarray(v, dtype=np.float64)
    tgt = np.asarray(targets, dtype=np.float64)
    if float(np.nanmax(tgt)) >= 6000.0 and float(np.nanmax(z)) < 6000.0:
        raise ValueError(
            f"z_agl.max()={float(np.nanmax(z)):.1f} m < 6000 m; refuse 450 hPa hold"
        )
    *lead, nlev = z.shape
    out_u = np.full((*lead, tgt.size), np.nan, dtype=np.float64)
    out_v = np.full((*lead, tgt.size), np.nan, dtype=np.float64)
    flat = int(np.prod(lead)) if lead else 1
    zf = z.reshape(flat, nlev)
    uf = uu.reshape(flat, nlev)
    vf = vv.reshape(flat, nlev)
    ou = out_u.reshape(flat, tgt.size)
    ov = out_v.reshape(flat, tgt.size)
    for i in range(flat):
        ok = np.isfinite(zf[i]) & np.isfinite(uf[i]) & (zf[i] >= -50.0)
        if int(np.count_nonzero(ok)) < 2:
            continue
        zz = zf[i, ok]
        order = np.argsort(zz)
        zz = zz[order]
        ou[i] = np.interp(tgt, zz, uf[i, ok][order])
        ov[i] = np.interp(tgt, zz, vf[i, ok][order])
    return out_u, out_v


def mean_layer_wind(u: np.ndarray, v: np.ndarray, z: np.ndarray, z0: float, z1: float) -> tuple[np.ndarray, np.ndarray]:
    """Thickness-weighted mean wind between z0 and z1 AGL."""
    targets = np.linspace(z0, z1, 7)
    ui, vi = interpolate_wind_to_agl(z, u, v, targets)
    return np.nanmean(ui, axis=-1), np.nanmean(vi, axis=-1)


def bunkers_right_mover(u: np.ndarray, v: np.ndarray, z_agl: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bunkers (2000) right-mover storm motion from the 0-6 km wind profile."""
    um, vm = mean_layer_wind(u, v, z_agl, 0.0, 6000.0)
    u0, v0 = interpolate_wind_to_agl(z_agl, u, v, np.array([0.0]))
    u6, v6 = interpolate_wind_to_agl(z_agl, u, v, np.array([6000.0]))
    du = u6[..., 0] - u0[..., 0]
    dv = v6[..., 0] - v0[..., 0]
    mag = np.hypot(du, dv)
    mag = np.where(mag < 1e-6, np.nan, mag)
    # Right of the shear vector: (D_y, -D_x) / |D|. MetPy / Bunkers RM.
    # Westerly shear (D_x>0, D_y=0) therefore moves the storm to the south.
    nx = dv / mag
    ny = -du / mag
    return um + BUNKERS_DEV * nx, vm + BUNKERS_DEV * ny


def srh_layer(
    u: np.ndarray,
    v: np.ndarray,
    z_agl: np.ndarray,
    z_top: float,
    storm_u: np.ndarray,
    storm_v: np.ndarray,
    n_samp: int = 9,
) -> np.ndarray:
    """Storm-relative helicity (m² s⁻²) from 0 to z_top AGL."""
    tgt = np.linspace(0.0, z_top, n_samp)
    ui, vi = interpolate_wind_to_agl(u=u, v=v, z_agl=z_agl, targets=tgt)
    su = np.asarray(storm_u, dtype=np.float64)[..., None]
    sv = np.asarray(storm_v, dtype=np.float64)[..., None]
    ru = ui - su
    rv = vi - sv
    # Discrete SRH, Davies-Jones (1990) / MetPy sign: sum of (r_{i+1} x r_i) . k.
    # Positive for a hodograph that veers with height relative to the storm.
    # Fixed 2026-11-09: the earlier r_i x r_{i+1} form returned the negative.
    cross = ru[..., 1:] * rv[..., :-1] - ru[..., :-1] * rv[..., 1:]
    return np.nansum(cross, axis=-1)


def srh01_bunkers(u: np.ndarray, v: np.ndarray, z_agl: np.ndarray) -> np.ndarray:
    cu, cv = bunkers_right_mover(u, v, z_agl)
    return srh_layer(u, v, z_agl, 1000.0, cu, cv)


def bwd06(u: np.ndarray, v: np.ndarray, z_agl: np.ndarray) -> np.ndarray:
    u0, v0 = interpolate_wind_to_agl(z_agl, u, v, np.array([10.0]))
    u6, v6 = interpolate_wind_to_agl(z_agl, u, v, np.array([6000.0]))
    return bulk_wind_difference(u0[..., 0], v0[..., 0], u6[..., 0], v6[..., 0])
