"""Stage 0: report Theil-Sen maps + outbreak GPD + NARR STP when present."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from convective_evt.config import (
    EARLY,
    LATE,
    OUTPUTS,
    OUTBREAK_Q,
    SPC_CSV,
    YEAR_END,
    YEAR_START,
)
from convective_evt.grid import annual_counts, smooth_gaussian, west_east_masks
from convective_evt.outbreak import daily_counts, fit_gpd, pool_days
from convective_evt.spc import ef1_plus, in_window, load_spc, years_lats_lons
from convective_evt.theil_sen import meridian_means, slope_field


def run(spc_path: Path = SPC_CSV, out_dir: Path = OUTPUTS) -> dict:
    if not spc_path.exists():
        raise FileNotFoundError(
            f"SPC CSV missing at {spc_path}. Run scripts/fetch_spc.py first."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    recs = in_window(load_spc(spc_path), YEAR_START, YEAR_END)
    report = {
        "n_tornadoes": len(recs),
        "n_ef1_plus": len(ef1_plus(recs)),
        "year_start": YEAR_START,
        "year_end": YEAR_END,
        "stp": "not_run",
        "stp_note": "NARR STP not ingested. Report-side numbers only; environment gate needs STP.",
    }
    for label, subset in (("all", recs), ("ef1_plus", ef1_plus(recs))):
        years, lats, lons = years_lats_lons(subset)
        year_list, glons, glats, counts = annual_counts(
            years, lats, lons, YEAR_START, YEAR_END
        )
        smooth = smooth_gaussian(counts)
        slopes, pvals = slope_field(year_list, smooth)
        west, east = west_east_masks(glons, glats)
        gate = meridian_means(slopes, west, east)
        np.savez(
            out_dir / f"report_slopes_{label}.npz",
            lons=glons,
            lats=glats,
            slopes=slopes,
            pvals=pvals,
            years=year_list,
        )
        report[label] = {
            **gate,
            "n_events": int(len(subset)),
        }

    daily = daily_counts(recs, YEAR_START, YEAR_END)
    full = pool_days(daily, YEAR_START, YEAR_END)
    early = pool_days(daily, *EARLY)
    late = pool_days(daily, *LATE)
    report["outbreak_gpd"] = {
        "full": fit_gpd(full, OUTBREAK_Q),
        "early": fit_gpd(early, OUTBREAK_Q),
        "late": fit_gpd(late, OUTBREAK_Q),
        "early_years": list(EARLY),
        "late_years": list(LATE),
        "quantile": OUTBREAK_Q,
    }
    # Strict sign pattern (west < 0 < east) is Gensini's environment sentence.
    # It applies to accumulated STP. All-ratings reports can miss it because of
    # F0 inflation and the Kansas cell.
    report["eastward_contrast"] = bool(report["all"]["eastward_contrast"])
    report["ef1_sign_pattern"] = bool(report["ef1_plus"]["sign_pattern"])
    stp_json = out_dir / "stp_report.json"
    if stp_json.exists():
        stp = json.loads(stp_json.read_text())
        report["stp"] = stp
        report["stp_note"] = "NARR annual accumulated diurnal-max STP, 1979-2017."
        report["gate_pass"] = bool(stp.get("sign_pattern"))
        report["stp_regional_sign"] = bool(stp.get("regional_sign"))
    else:
        report["gate_pass"] = False
    (out_dir / "stage0_report.json").write_text(json.dumps(report, indent=2) + "\n")
    return report
