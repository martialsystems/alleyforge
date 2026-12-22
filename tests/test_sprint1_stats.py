# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Tests for sprint1 statistics (Hamed-Rao fallback)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "research" / "sprint1"))
from s1lib import mk_hamed_rao, mk_original  # noqa: E402

# AR(1), phi=-0.95, seed 0, n=20: the Hamed-Rao variance factor comes out <= 0.
NEG = np.array([0.0, 0.18, -0.15, 1.03, -0.53, 0.41, 0.51, 1.45, 0.3, -0.16, -0.19, 0.58,
                0.61, -1.69, 2.7, -2.4, 3.06, -1.84, 3.14, -0.76])


def test_nonpositive_factor_falls_back_to_original_variance() -> None:
    r = mk_hamed_rao(NEG)
    assert r["variance_factor"] <= 0.0
    assert r["variance_factor_nonpositive"] is True
    assert r["fallback"] == "original_mk_variance"
    assert abs(r["z"] - mk_original(NEG)["z"]) < 1e-12
    assert 0.0 <= r["tfpw_p"] <= 1.0
    assert abs(r["z"]) < 10.0


def test_positive_factor_unchanged_path() -> None:
    x = np.arange(30, dtype=float) + np.sin(np.arange(30))
    r = mk_hamed_rao(x)
    assert r["variance_factor"] > 0.0
    assert r["variance_factor_nonpositive"] is False
    assert "fallback" not in r
