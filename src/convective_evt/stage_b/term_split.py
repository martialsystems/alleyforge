# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Theil-Sen of STP factor fields. Documentation for the later three-way compare.

Not a new Stage B gate. Not a promotion. ERA5 annual files on disk are the
STP product only, so ERA5 terms stay empty until a terms ingest exists.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from convective_evt.config import YEAR_END, YEAR_START
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.era5 import theil_sen_from_cube

TERM_NAMES = ("cape", "lcl", "srh", "bwd")

# Locked recipe for the proxy table. Not a new Stage B gate.
RECIPE = {
    "lcl": "(2000-SBLCL)/1000; higher is more favorable for STP",
    "accumulation": (
        "daily max of each factor, then annual sum; "
        "not the factors of the annual-max STP product"
    ),
    "cin_mask": (
        "zeros the STP product at |CIN|>=50; "
        "factor cubes are the unmasked slots that enter the product"
    ),
    "unmasked_slopes": (
        "unmasked factor slopes can look cleaner than their weight "
        "inside the CIN-masked product"
    ),
    "not_a_gate": True,
}


def term_annual_path(directory: Path, source: str, term: str, year: int) -> Path:
    return directory / f"{source}_{term}_{year}.npz"


def load_term_cube(directory: Path, source: str, term: str, year0: int, year1: int) -> np.ndarray | None:
    paths = [term_annual_path(directory, source, term, y) for y in range(year0, year1 + 1)]
    if not all(p.is_file() for p in paths):
        return None
    return np.stack([np.load(p)["annual"] for p in paths], axis=0)


def term_gate(years: np.ndarray, cube: np.ndarray) -> dict[str, Any]:
    ts = theil_sen_from_cube(years, cube)
    return {
        "west_mean_slope": float(ts["west_mean_slope"]),
        "east_mean_slope": float(ts["east_mean_slope"]),
        "sign_pattern": bool(ts["sign_pattern"]),
        "east_minus_west": float(ts["east_minus_west"]),
    }


def summarize_source(
    directory: Path,
    source: str,
    year0: int = YEAR_START,
    year1: int = YEAR_END,
) -> dict[str, Any]:
    years = np.arange(year0, year1 + 1)
    terms: dict[str, Any] = {}
    missing: list[str] = []
    for name in TERM_NAMES:
        cube = load_term_cube(directory, source, name, year0, year1)
        if cube is None:
            missing.append(name)
            continue
        terms[name] = term_gate(years, cube)
    return {
        "source": source,
        "year_start": year0,
        "year_end": year1,
        "terms": terms,
        "missing": missing,
        "complete": not missing,
    }


def dipole_slots(summary: dict[str, Any]) -> list[str]:
    """Term names whose west/east Theil-Sen recovers west < 0 < east."""
    out: list[str] = []
    for name, rec in (summary.get("terms") or {}).items():
        if rec.get("sign_pattern"):
            out.append(name)
    return out


def write_report(cfg: StageBConfig | None = None) -> dict[str, Any]:
    cfg = cfg or StageBConfig()
    out_dir = cfg.term_split_dir
    proxy = summarize_source(out_dir, "proxy")
    era5 = summarize_source(out_dir, "era5")
    narr_true = summarize_source(out_dir, "narr_true")
    report = {
        "schema": "martialsys.alleyforge.term_split",
        "not_a_gate": True,
        "not_tornado_counts": True,
        "not_2050": True,
        "recipe": dict(RECIPE),
        "proxy": proxy,
        "era5": era5,
        "narr_true": narr_true,
        "proxy_dipole_slots": dipole_slots(proxy),
        "era5_dipole_slots": dipole_slots(era5),
        "narr_true_dipole_slots": dipole_slots(narr_true),
        "era5_note": (
            "ERA5 annual files on disk are the STP product, not CAPE/LCL/SRH/BWD "
            "cubes. ERA5 terms stay empty until a terms ingest writes them."
        ),
        "locked_reading": (
            "On this tree, Stage 0 west < 0 < east is a CAPE/LCL dipole that "
            "survives two both-up wind substitutions. It is not a helicity/shear "
            "dipole. Stage B stays incomplete. Stage C stays closed."
        ),
    }
    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    dest = cfg.out_dir / "term_split.json"
    import json

    dest.write_text(json.dumps(report, indent=2) + "\n")
    report["path"] = str(dest)
    return report
