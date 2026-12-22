# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Known-profile SRH and 0-6 km shear."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.stage_b.layers import (
    bunkers_right_mover,
    bwd06,
    height_agl_gpm,
    height_agl_m,
    interpolate_wind_to_agl,
    splice_surface_wind,
    srh_layer,
)


def test_height_agl_from_geopotential() -> None:
    z = np.array([1000.0, 2000.0]) * 9.80665
    z0 = np.array([1000.0]) * 9.80665
    h = height_agl_m(z, z0)
    assert np.allclose(h, [0.0, 1000.0], atol=1e-6)


def test_bwd06_recovers_imposed_hodograph() -> None:
    z = np.array([0.0, 3000.0, 6000.0])
    u = np.array([0.0, 10.0, 20.0])
    v = np.array([0.0, 0.0, 0.0])
    # reshape to (lat, lon, lev)
    z3 = np.broadcast_to(z, (2, 2, 3)).copy()
    u3 = np.broadcast_to(u, (2, 2, 3)).copy()
    v3 = np.broadcast_to(v, (2, 2, 3)).copy()
    b = bwd06(u3, v3, z3)
    assert np.allclose(b, 20.0, atol=0.2)


def test_srh_nonzero_when_veering() -> None:
    z = np.linspace(0.0, 1000.0, 6)
    # Clockwise veering hodograph (not a straight line through the origin).
    u = np.array([0.0, 5.0, 10.0, 10.0, 8.0, 6.0])
    v = np.array([0.0, 0.0, 2.0, 8.0, 10.0, 10.0])
    z3 = np.broadcast_to(z, (1, 1, 6)).copy()
    u3 = np.broadcast_to(u, (1, 1, 6)).copy()
    v3 = np.broadcast_to(v, (1, 1, 6)).copy()
    srh = srh_layer(u3, v3, z3, 1000.0, storm_u=0.0, storm_v=0.0)
    assert float(np.asarray(srh).ravel()[0]) != 0.0


def test_interp_is_linear() -> None:
    z = np.array([0.0, 1000.0])
    u = np.array([0.0, 10.0])
    v = np.array([0.0, 0.0])
    ui, vi = interpolate_wind_to_agl(z, u, v, np.array([500.0]))
    assert np.isclose(ui[0], 5.0)
    assert np.isclose(vi[0], 0.0)


def test_height_agl_gpm_does_not_divide_by_g() -> None:
    z = np.array([1500.0, 2500.0])
    z0 = np.array([500.0])
    h = height_agl_gpm(z, z0)
    assert np.allclose(h, [1000.0, 2000.0])


def test_bunkers_rm_is_right_of_westerly_shear() -> None:
    z = np.array([0.0, 6000.0])
    u = np.array([0.0, 20.0])
    v = np.array([0.0, 0.0])
    z3 = np.broadcast_to(z, (1, 1, 2)).copy()
    u3 = np.broadcast_to(u, (1, 1, 2)).copy()
    v3 = np.broadcast_to(v, (1, 1, 2)).copy()
    cu, cv = bunkers_right_mover(u3, v3, z3)
    # Mean wind (10, 0). RM deviation is 7.5 m s⁻¹ to the south.
    assert np.isclose(cu[0, 0], 10.0, atol=0.1)
    assert np.isclose(cv[0, 0], -7.5, atol=0.1)


def test_short_profile_refuses_6km_hold() -> None:
    z = np.array([0.0, 2000.0, 4500.0])
    u = np.array([0.0, 10.0, 20.0])
    v = np.array([0.0, 0.0, 0.0])
    z3 = np.broadcast_to(z, (1, 1, 3)).copy()
    u3 = np.broadcast_to(u, (1, 1, 3)).copy()
    v3 = np.broadcast_to(v, (1, 1, 3)).copy()
    try:
        bwd06(u3, v3, z3)
    except ValueError as exc:
        assert "6000" in str(exc)
    else:
        raise AssertionError("short profile must not hold 450 hPa as 6 km")


def test_splice_10m_stops_constant_extrapolation() -> None:
    z = np.array([[[200.0, 6000.0]]])
    u = np.array([[[15.0, 25.0]]])
    v = np.array([[[0.0, 0.0]]])
    held = bwd06(u, v, z)
    zs, us, vs = splice_surface_wind(z, u, v, u10=np.array([[0.0]]), v10=np.array([[0.0]]))
    spliced = bwd06(us, vs, zs)
    # Without 10 m, interp holds 15 m s⁻¹ down to 10 m (BWD ~10).
    # With 10 m = 0, BWD is ~25.
    assert float(held.ravel()[0]) < 15.0
    assert float(spliced.ravel()[0]) > 20.0
