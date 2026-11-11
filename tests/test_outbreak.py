"""GPD fit recovers a known exponential tail (ξ near 0)."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.outbreak import fit_gpd


def test_exponential_exceedances_have_small_shape() -> None:
    rng = np.random.default_rng(0)
    # Values above a high quantile of an exponential are again exponential.
    values = rng.exponential(scale=4.0, size=4000)
    fit = fit_gpd(values, q=0.90)
    assert fit["n_exceed"] >= 10
    assert abs(fit["xi"]) < 0.25
    assert 2.0 < fit["sigma"] < 7.0
