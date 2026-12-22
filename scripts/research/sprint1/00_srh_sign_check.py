# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 1 check: sign convention of stage_b.layers.srh_layer.

Davies-Jones (1990) / MetPy convention: SRH = sum[(u_{i+1}-cx)(v_i-cy) - (u_i-cx)(v_{i+1}-cy)],
positive for a hodograph that veers (turns clockwise) with height relative to the storm.
"""
import json, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src")]
from convective_evt.stage_b.layers import srh_layer, srh01_bunkers  # noqa: E402

def reference_srh(u, v, cu, cv):
    ru, rv = u - cu, v - cv
    return float(np.sum(ru[1:] * rv[:-1] - ru[:-1] * rv[1:]))

z = np.array([10.0, 250.0, 500.0, 750.0, 1000.0, 3000.0, 6000.0, 9000.0])
# Classic veering profile: southeasterly at the surface, southerly, southwesterly, westerly aloft.
spd = np.array([5, 10, 12, 14, 15, 20, 25, 30.0])
dirto = np.deg2rad(np.array([315, 340, 0, 15, 30, 45, 60, 70.0]))  # direction wind blows TOWARD, clockwise from north
u = spd * np.sin(dirto); v = spd * np.cos(dirto)
tgt = np.linspace(0, 1000, 9)
ui = np.interp(tgt, z, u); vi = np.interp(tgt, z, v)
repo_zero = float(np.asarray(srh_layer(u[None], v[None], z[None], 1000.0, 0.0, 0.0)).ravel()[0])
ref_zero = reference_srh(ui, vi, 0.0, 0.0)
repo_rm = float(np.asarray(srh01_bunkers(u[None], v[None], z[None])).ravel()[0])
out = {"repo_srh_layer_storm0": repo_zero, "reference_davies_jones_storm0": ref_zero,
       "repo_srh01_bunkers": repo_rm,
       "sign_flipped": bool(np.sign(repo_zero) == -np.sign(ref_zero) and ref_zero != 0)}
print(json.dumps(out, indent=2))
