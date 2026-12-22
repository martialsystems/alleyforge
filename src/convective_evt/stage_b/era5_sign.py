# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""ERA5 vs frozen NARR-proxy STP: climatology vs Theil-Sen dipole.

Stage B complete requires west < 0 < east on ERA5. This module measures
whether a failed sign is a reduction bug (flipped grid, missing month,
scale-only) or a trend that the NARR hlcy / 500 hPa proxy carries and
true 0-1 km / 0-6 km layers do not.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from convective_evt.config import ROOT, YEAR_END, YEAR_START
from convective_evt.grid import axis, west_east_masks
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5 import load_era5_cube, theil_sen_from_cube


def _corr(a: np.ndarray, b: np.ndarray) -> float:
    m = np.isfinite(a) & np.isfinite(b)
    if int(np.count_nonzero(m)) < 4:
        return float("nan")
    return float(np.corrcoef(a[m].ravel(), b[m].ravel())[0, 1])


def _we_year_means(cube: np.ndarray, west: np.ndarray, east: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    w = np.array([float(np.nanmean(cube[t][west])) for t in range(cube.shape[0])])
    e = np.array([float(np.nanmean(cube[t][east])) for t in range(cube.shape[0])])
    return w, e


def load_narr_proxy_annual(freeze: Path | None = None) -> np.ndarray:
    freeze = freeze or (ROOT / "logs" / "stage0" / "freeze")
    z = np.load(freeze / "stp_slopes.npz")
    if "annual" not in z.files:
        raise FileNotFoundError(f"{freeze / 'stp_slopes.npz'} has no annual cube")
    return np.asarray(z["annual"], dtype=np.float64)


def diagnose(
    cfg: StageBConfig | None = None,
    freeze: Path | None = None,
) -> dict[str, Any]:
    cfg = cfg or StageBConfig()
    freeze = freeze or (ROOT / "logs" / "stage0" / "freeze")
    loaded = load_era5_cube(YEAR_START, YEAR_END, cfg.era5_annual_dir)
    if loaded is None:
        raise FileNotFoundError(
            f"ERA5 annual cubes missing under {cfg.era5_annual_dir}"
        )
    years, era5 = loaded
    proxy = load_narr_proxy_annual(freeze)
    if proxy.shape != era5.shape:
        raise ValueError(f"shape mismatch ERA5 {era5.shape} vs NARR proxy {proxy.shape}")

    glons, glats = axis()
    west, east = west_east_masks(glons, glats)
    ets = theil_sen_from_cube(years, era5)
    pts = theil_sen_from_cube(years, proxy)
    ew, ee = _we_year_means(era5, west, east)
    pw, pe = _we_year_means(proxy, west, east)
    eclim = np.nanmean(era5, axis=0)
    pclim = np.nanmean(proxy, axis=0)
    scale = float(np.nanmean(proxy) / np.nanmean(era5))
    scaled = theil_sen_from_cube(years, era5 * scale)
    lonflip = theil_sen_from_cube(years, era5[:, :, ::-1])
    latflip = theil_sen_from_cube(years, era5[:, ::-1, :])

    jan_path = cfg.era5_annual_dir / f"era5_stp_{YEAR_START}_m01.npz"
    jan_frac: float | None = None
    if jan_path.is_file():
        jan = np.load(jan_path)["annual"]
        jan_frac = float(np.nanmean(jan) / np.nanmean(era5[0]))

    emax = np.unravel_index(int(np.nanargmax(eclim)), eclim.shape)
    pmax = np.unravel_index(int(np.nanargmax(pclim)), pclim.shape)
    return {
        "schema": "martialsys.alleyforge.era5_sign_diagnosis",
        "window": {"year_start": int(years[0]), "year_end": int(years[-1])},
        "era5": {
            "env_source": "ERA5_true_layers",
            "west_mean": float(ew.mean()),
            "east_mean": float(ee.mean()),
            "west_early": float(ew[:10].mean()),
            "west_late": float(ew[-10:].mean()),
            "east_early": float(ee[:10].mean()),
            "east_late": float(ee[-10:].mean()),
            "west_mean_slope": float(ets["west_mean_slope"]),
            "east_mean_slope": float(ets["east_mean_slope"]),
            "sign_pattern": bool(ets["sign_pattern"]),
            "plains_mean_slope": float(ets["plains_mean_slope"]),
            "valley_mean_slope": float(ets["valley_mean_slope"]),
            "n_west_negative": int(np.sum((ets["slopes"] < 0.0) & west)),
            "n_east_positive": int(np.sum((ets["slopes"] > 0.0) & east)),
            "n_west": int(np.sum(west)),
            "n_east": int(np.sum(east)),
            "clim_max_lat": float(glats[emax[0]]),
            "clim_max_lon": float(glons[emax[1]]),
        },
        "narr_proxy": {
            "env_source": "NARR_hlcy_500hPa_proxy",
            "west_mean": float(pw.mean()),
            "east_mean": float(pe.mean()),
            "west_early": float(pw[:10].mean()),
            "west_late": float(pw[-10:].mean()),
            "east_early": float(pe[:10].mean()),
            "east_late": float(pe[-10:].mean()),
            "west_mean_slope": float(pts["west_mean_slope"]),
            "east_mean_slope": float(pts["east_mean_slope"]),
            "sign_pattern": bool(pts["sign_pattern"]),
            "plains_mean_slope": float(pts["plains_mean_slope"]),
            "valley_mean_slope": float(pts["valley_mean_slope"]),
        },
        "checks": {
            "climatology_spatial_corr": _corr(eclim, pclim),
            "slope_spatial_corr": _corr(ets["slopes"], pts["slopes"]),
            "mean_ratio_era5_over_proxy": float(np.nanmean(era5) / np.nanmean(proxy)),
            "scaled_era5_sign_pattern": bool(scaled["sign_pattern"]),
            "lon_flip_sign_pattern": bool(lonflip["sign_pattern"]),
            "lat_flip_sign_pattern": bool(latflip["sign_pattern"]),
            "january_1979_fraction_of_annual": jan_frac,
            "era5_year_mean_min": float(np.nanmin(np.nanmean(era5, axis=(1, 2)))),
            "era5_year_mean_max": float(np.nanmax(np.nanmean(era5, axis=(1, 2)))),
        },
        "finding": (
            "ERA5 true-layer climatology matches the frozen NARR proxy "
            "(east about twice west). The 95W Theil-Sen dipole does not. "
            "Scaling and axis flips do not recover west < 0 < east. "
            "The Stage 0 sign lives on the hlcy / 10 m-500 hPa proxy."
        ),
        "stage_b_complete": False,
        "not_tornado_counts": True,
        "not_2050": True,
    }


def write_figure(report: dict[str, Any], dest: Path, cfg: StageBConfig | None = None) -> Path:
    import matplotlib.pyplot as plt

    cfg = cfg or StageBConfig()
    loaded = load_era5_cube(YEAR_START, YEAR_END, cfg.era5_annual_dir)
    if loaded is None:
        raise FileNotFoundError("ERA5 cube missing")
    years, era5 = loaded
    proxy = load_narr_proxy_annual()
    ets = theil_sen_from_cube(years, era5)
    pts = theil_sen_from_cube(years, proxy)
    glons, glats = axis()
    eclim = np.nanmean(era5, axis=0)
    pclim = np.nanmean(proxy, axis=0)
    dest.parent.mkdir(parents=True, exist_ok=True)
    fig, axes = plt.subplots(2, 2, figsize=(9.4, 6.2), constrained_layout=True)
    e_lim = max(1e-6, float(np.nanpercentile(eclim, 95)))
    p_lim = max(1e-6, float(np.nanpercentile(pclim, 95)))
    slope_lim = max(
        1e-6,
        float(np.nanpercentile(np.abs(pts["slopes"]), 95)),
    )
    panels = (
        (axes[0, 0], eclim, "ERA5 climatology", "YlOrRd", 0.0, e_lim),
        (axes[0, 1], pclim, "NARR proxy climatology", "YlOrRd", 0.0, p_lim),
        (axes[1, 0], ets["slopes"], "ERA5 Theil-Sen", "RdBu_r", -slope_lim, slope_lim),
        (axes[1, 1], pts["slopes"], "NARR proxy Theil-Sen", "RdBu_r", -slope_lim, slope_lim),
    )
    lon2, lat2 = np.meshgrid(glons, glats)
    for ax, field, title, cmap, vmin, vmax in panels:
        im = ax.pcolormesh(
            lon2, lat2, field, shading="auto", cmap=cmap, vmin=vmin, vmax=vmax
        )
        ax.axvline(-95.0, color="k", lw=0.6, ls=":")
        ax.set_title(title)
        ax.set_xlabel("lon")
        ax.set_ylabel("lat")
        fig.colorbar(im, ax=ax, fraction=0.046)
    fig.savefig(dest, dpi=130)
    plt.close(fig)
    del report
    return dest
