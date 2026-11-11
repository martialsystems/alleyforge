"""Daily CONUS count as outbreak-size proxy; GPD on high exceedances."""

from __future__ import annotations

from collections import Counter

import numpy as np
from scipy.stats import genpareto

from convective_evt.spc import TornadoRecord


def daily_counts(records: list[TornadoRecord], year0: int, year1: int) -> dict[int, np.ndarray]:
    """Map year -> array of daily totals (days with at least one tornado)."""
    by_year: dict[int, Counter[tuple[int, int]]] = {}
    for r in records:
        if year0 <= r.year <= year1:
            by_year.setdefault(r.year, Counter())[(r.month, r.day)] += 1
    return {y: np.array(list(c.values()), dtype=np.float64) for y, c in sorted(by_year.items())}


def pool_days(daily: dict[int, np.ndarray], y0: int, y1: int) -> np.ndarray:
    chunks = [v for y, v in daily.items() if y0 <= y <= y1]
    if not chunks:
        return np.array([], dtype=np.float64)
    return np.concatenate(chunks)


def fit_gpd(values: np.ndarray, q: float) -> dict[str, float]:
    if values.size < 20:
        raise ValueError("too few outbreak days to fit a GPD")
    u = float(np.quantile(values, q))
    z = values[values > u] - u
    if z.size < 10:
        raise ValueError("too few exceedances")
    # scipy genpareto shape c is ξ; floc fixed at 0 for exceedances.
    xi, _loc, sigma = genpareto.fit(z, floc=0.0)
    return {
        "threshold": u,
        "n_exceed": int(z.size),
        "xi": float(xi),
        "sigma": float(sigma),
        "mean_excess": float(np.mean(z)),
    }
