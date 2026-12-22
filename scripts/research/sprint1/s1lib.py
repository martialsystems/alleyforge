# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 1 statistics. Pre-registered in logs/research/sprint1/preregistration.md."""
from __future__ import annotations

import json
import sys
from math import erf, exp, sqrt
from pathlib import Path

import numpy as np
from scipy.stats import theilslopes

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "src")]

SEED = 20261109
N_BOOT = 10_000


def out_dir(argv: list[str]) -> Path:
    d = Path(argv[1]) if len(argv) > 1 else ROOT / "logs" / "research" / "sprint1"
    d.mkdir(parents=True, exist_ok=True)
    return d


def dump(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, default=_conv) + "\n", encoding="utf-8")


def _conv(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def _norm_sf2(z: float) -> float:
    return 2.0 * (1.0 - 0.5 * (1.0 + erf(abs(z) / sqrt(2.0))))


def _mk_s(x: np.ndarray) -> tuple[float, float]:
    n = len(x)
    s = 0.0
    for i in range(n - 1):
        s += np.sign(x[i + 1:] - x[i]).sum()
    _, counts = np.unique(x, return_counts=True)
    var = (n * (n - 1) * (2 * n + 5) - np.sum(counts * (counts - 1) * (2 * counts + 5))) / 18.0
    return float(s), float(var)


def mk_original(x: np.ndarray) -> dict:
    x = np.asarray(x, dtype=np.float64)
    s, var = _mk_s(x)
    z = 0.0 if s == 0 else (s - np.sign(s)) / sqrt(var)
    return {"S": s, "z": float(z), "p": _norm_sf2(z), "sen_slope": float(theilslopes(x).slope)}


def mk_hamed_rao(x: np.ndarray) -> dict:
    """Modified MK, Hamed and Rao (1998): variance inflated by significant rank autocorrelation."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    s, var = _mk_s(x)
    t = np.arange(1, n + 1, dtype=np.float64)
    slope = theilslopes(x, t).slope
    detr = x - slope * t
    r = np.argsort(np.argsort(detr)).astype(np.float64)
    r = r - r.mean()
    denom = np.sum(r * r)
    acf = np.array([np.sum(r[:-k] * r[k:]) / denom for k in range(1, n)])
    sig = np.abs(acf) > 1.96 / sqrt(n)
    k = np.arange(1, n)
    corr = 1.0 + 2.0 / (n * (n - 1) * (n - 2)) * np.sum(((n - k) * (n - k - 1) * (n - k - 2) * acf)[sig])
    corr = float(corr)
    out = {"S": s, "sen_slope": float(slope), "variance_factor": corr, "variance_factor_nonpositive": corr <= 0.0}
    if corr <= 0.0:
        # Hamed-Rao correction undefined here. Fall back to the uncorrected variance and report TFPW too.
        z = 0.0 if s == 0 else (s - np.sign(s)) / sqrt(var)
        out["fallback"] = "original_mk_variance"
        out["tfpw_p"] = mk_tfpw(x)["p"]
    else:
        z = 0.0 if s == 0 else (s - np.sign(s)) / sqrt(var * corr)
    out["z"] = float(z)
    out["p"] = _norm_sf2(z)
    return out


def mk_tfpw(x: np.ndarray) -> dict:
    """Trend-free pre-whitening (Yue et al. 2002), then original MK."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    t = np.arange(1, n + 1, dtype=np.float64)
    b = theilslopes(x, t).slope
    y = x - b * t
    yc = y - y.mean()
    r1 = float(np.sum(yc[:-1] * yc[1:]) / np.sum(yc * yc))
    yp = y[1:] - r1 * y[:-1]
    out = mk_original(yp + b * t[1:])
    out["lag1_r"] = r1
    return out


def pettitt(x: np.ndarray, years: np.ndarray) -> dict:
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    sgn = np.sign(x[None, :] - x[:, None])  # [i, j] = sign(x_j - x_i)
    u = np.array([sgn[: t + 1, t + 1:].sum() for t in range(n - 1)])
    k = float(np.max(np.abs(u)))
    t = int(np.argmax(np.abs(u)))
    p = min(1.0, 2.0 * exp(-6.0 * k * k / (n ** 3 + n ** 2)))
    return {"K": k, "first_year_after_break": int(years[t + 1]), "p_approx": p}


def snht(x: np.ndarray, years: np.ndarray, n_mc: int = 10_000) -> dict:
    def stat(v: np.ndarray) -> tuple[float, int]:
        z = (v - v.mean()) / v.std(ddof=1)
        n = len(z)
        ks = np.arange(1, n)
        c = np.cumsum(z)[:-1]
        tt = ks * (c / ks) ** 2 + (n - ks) * ((z.sum() - c) / (n - ks)) ** 2
        i = int(np.argmax(tt))
        return float(tt[i]), i

    t0, i = stat(np.asarray(x, dtype=np.float64))
    rng = np.random.default_rng(SEED)
    null = np.array([stat(rng.standard_normal(len(x)))[0] for _ in range(n_mc)])
    return {"T0": t0, "first_year_after_break": int(years[i + 1]),
            "p_mc_iid_normal": float((1 + np.sum(null >= t0)) / (1 + n_mc))}


def bh(p: list[float]) -> list[float]:
    p = np.asarray(p, dtype=np.float64)
    m = len(p)
    order = np.argsort(p)
    q = p[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(m)
    out[order] = np.minimum(q, 1.0)
    return out.tolist()


def cbb_index(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    """One circular moving-block bootstrap index vector of length n."""
    nb = -(-n // block)
    starts = rng.integers(0, n, size=nb)
    idx = (starts[:, None] + np.arange(block)[None, :]) % n
    return idx.ravel()[:n]


def pct_ci(a: np.ndarray) -> list[float]:
    return [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]
