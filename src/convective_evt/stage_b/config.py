# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Stage B boxes and paths. ERA5 is the preferred environment source."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from convective_evt.config import ROOT, YEAR_END, YEAR_START


# Gensini-Brooks residual cells (environment vs reports).
KANSAS = {"lat": (37.0, 40.0), "lon": (-102.0, -95.0), "name": "kansas"}
AR_LA = {"lat": (31.0, 34.5), "lon": (-94.0, -89.5), "name": "ar_la"}

ARCO_ZARR = "gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3"
G = 9.80665


@dataclass(frozen=True)
class StageBConfig:
    year_start: int = YEAR_START
    year_end: int = YEAR_END
    seed: int = 0
    hidden: int = 96
    depth: int = 3
    n_freq: int = 6
    lr: float = 3e-3
    epochs: int = 200
    batch_env: int = 1024
    batch_exc: int = 256
    w_env: float = 1.0
    w_gpd: float = 0.35
    max_env_rel_l2: float = 0.25
    max_qq_mae: float = 0.25
    min_crps_skill: float = 0.05
    out_dir: Path = field(default_factory=lambda: ROOT / "logs" / "stage_b")
    era5_annual_dir: Path = field(default_factory=lambda: ROOT / "outputs" / "stage_b" / "era5_stp_annual")
    narr_true_annual_dir: Path = field(
        default_factory=lambda: ROOT / "outputs" / "stage_b" / "narr_true_stp_annual"
    )
    cds_cache: Path = field(default_factory=lambda: ROOT / "data" / "interim" / "era5")
    term_split_dir: Path = field(
        default_factory=lambda: ROOT / "outputs" / "stage_b" / "term_split"
    )
