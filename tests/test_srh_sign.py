# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""SRH sign convention: Davies-Jones (1990) / MetPy. Veering hodograph -> positive SRH."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from convective_evt.stage_b.layers import srh_layer  # noqa: E402

Z = np.array([10.0, 250.0, 500.0, 750.0, 1000.0, 3000.0, 6000.0, 9000.0])
SPD = np.array([5, 10, 12, 14, 15, 20, 25, 30.0])
DIR_TO = np.deg2rad(np.array([315, 340, 0, 15, 30, 45, 60, 70.0]))
U = SPD * np.sin(DIR_TO)
V = SPD * np.cos(DIR_TO)


def _reference(u, v, cu, cv):
    ru, rv = u - cu, v - cv
    return float(np.sum(ru[1:] * rv[:-1] - ru[:-1] * rv[1:]))


def test_veering_profile_positive_srh() -> None:
    srh = float(np.asarray(srh_layer(U[None], V[None], Z[None], 1000.0, 0.0, 0.0)).ravel()[0])
    tgt = np.linspace(0.0, 1000.0, 9)
    ref = _reference(np.interp(tgt, Z, U), np.interp(tgt, Z, V), 0.0, 0.0)
    assert srh > 0.0
    assert abs(srh - ref) < 1e-9
    assert abs(srh - 160.0069) < 1e-3


def test_backing_profile_negative_srh() -> None:
    srh = float(np.asarray(srh_layer(U[None], -V[None], Z[None], 1000.0, 0.0, 0.0)).ravel()[0])
    assert srh < 0.0


def test_matches_metpy() -> None:
    mp = pytest.importorskip("metpy.calc")
    from metpy.units import units

    tgt = np.linspace(0.0, 1000.0, 9)
    ui, vi = np.interp(tgt, Z, U), np.interp(tgt, Z, V)
    pos, neg, tot = mp.storm_relative_helicity(
        tgt * units.m, ui * units("m/s"), vi * units("m/s"), depth=1000 * units.m,
        storm_u=0 * units("m/s"), storm_v=0 * units("m/s"))
    ours = float(np.asarray(srh_layer(U[None], V[None], Z[None], 1000.0, 0.0, 0.0)).ravel()[0])
    assert abs(ours - tot.to("m^2/s^2").magnitude) < 1.0
