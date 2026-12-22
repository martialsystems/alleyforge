#!/usr/bin/env python3
# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""CDS CONUS ingest: month in, 1° annual cube out, raw 3-hourly deleted.

Requires ~/.cdsapirc (url + personal access token). Accept the ERA5
single-level and pressure-level terms on the CDS website once.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from convective_evt.stage_b.config import StageBConfig  # noqa: E402
from convective_evt.stage_b.era5_cds import (  # noqa: E402
    cds_configured,
    cds_rc_path,
    pl_request,
    process_year,
    sl_request,
)


def _parse(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--year", type=int, help="single year (default 1979 if no range)")
    p.add_argument("--year0", type=int, help="first year inclusive")
    p.add_argument("--year1", type=int, help="last year inclusive")
    p.add_argument(
        "--month",
        type=int,
        nargs="+",
        help="subset of months 1-12 (default all). Still writes an annual-shaped cube.",
    )
    p.add_argument("--keep-raw", action="store_true", help="do not delete monthly NetCDFs")
    p.add_argument("--no-retrieve", action="store_true", help="reduce already-downloaded months only")
    p.add_argument("--dry-run", action="store_true", help="print request shapes, do not call CDS")
    p.add_argument("--force", action="store_true", help="rebuild even if the annual cube exists")
    return p.parse_args(argv)


def _years(args: argparse.Namespace, cfg: StageBConfig) -> list[int]:
    if args.year0 is not None or args.year1 is not None:
        y0 = args.year0 if args.year0 is not None else cfg.year_start
        y1 = args.year1 if args.year1 is not None else cfg.year_end
        return list(range(y0, y1 + 1))
    if args.year is not None:
        return [args.year]
    return [cfg.year_start]


def main(argv: list[str] | None = None) -> int:
    args = _parse(argv)
    cfg = StageBConfig()
    years = _years(args, cfg)
    months = args.month
    if args.dry_run:
        y, m = years[0], (months[0] if months else 1)
        sl, pl = sl_request(y, m), pl_request(y, m)
        print(
            {
                "single_levels": "reanalysis-era5-single-levels",
                "pressure_levels": "reanalysis-era5-pressure-levels",
                "year": y,
                "month": m,
                "area": sl["area"],
                "times": sl["time"],
                "sl_vars": sl["variable"],
                "pl_vars": pl["variable"],
                "pl_levels": pl["pressure_level"],
            }
        )
        return 0
    if not args.no_retrieve and not cds_configured():
        print(
            f"No CDS key at {cds_rc_path()}. "
            "Write ~/.cdsapirc with url + key (or set CDSAPI_RC).",
            file=sys.stderr,
        )
        return 3
    from convective_evt.stage_b.term_split import TERM_NAMES, term_annual_path

    term_dir = cfg.term_split_dir
    for year in years:
        dest = cfg.era5_annual_dir / f"era5_stp_{year}.npz"
        factors_done = all(
            term_annual_path(term_dir, "era5", name, year).is_file() for name in TERM_NAMES
        )
        if dest.is_file() and factors_done and not args.force:
            print(f"skip existing {dest} and ERA5 factor cubes")
            try:
                from convective_evt.stage_b.progress import write_live

                write_live(cfg, year=year, month=12, phase="write")
            except Exception:
                pass
            continue
        if dest.is_file() and not factors_done:
            print(f"STP cube exists; re-pull CDS for ERA5 factor cubes {year}")
        process_year(
            year,
            months=months,
            cfg=cfg,
            retrieve=not args.no_retrieve,
            keep_raw=args.keep_raw,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
