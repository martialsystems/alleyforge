# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Investigate the 1994 proxy LCL anomaly from local files only (no downloads)."""
import json
import re
import sys

import numpy as np

import s1lib
from s1lib import dump
from convective_evt.grid import axis, west_east_masks
from convective_evt.stage_b.era5_sign import load_narr_proxy_annual

out = s1lib.out_dir(sys.argv)
TS = s1lib.ROOT / "outputs/stage_b/term_split"
YEARS = np.arange(1979, 2018)
glons, glats = axis()
west, east = west_east_masks(glons, glats)
res = {"schema": "alleyforge.sprint1.lcl_1994", "box_means": {}, "z_1994": {}}
cubes = {}
for src in ("proxy", "era5"):
    for t in ("cape", "lcl", "srh", "bwd"):
        yrs = YEARS if src == "proxy" else YEARS[1:]
        c = np.stack([np.load(TS / f"{src}_{t}_{y}.npz")["annual"] for y in yrs]).astype(float)
        cubes[(src, t)] = (yrs, c)
        for b, m in (("west", west), ("east", east)):
            s = np.array([c[i][m].mean() for i in range(len(yrs))])
            o = s[yrs != 1994]
            res["z_1994"][f"{src}_{t}_{b}"] = float((s[yrs == 1994][0] - o.mean()) / o.std(ddof=1))
            res["box_means"][f"{src}_{t}_{b}"] = {"1994": float(s[yrs == 1994][0]), "other_mean": float(o.mean()),
                                                  "other_min": float(o.min()), "other_max": float(o.max())}
stp = load_narr_proxy_annual()
for b, m in (("west", west), ("east", east)):
    s = np.array([stp[i][m].mean() for i in range(len(YEARS))]); o = s[YEARS != 1994]
    res["z_1994"][f"proxy_stp_{b}"] = float((s[YEARS == 1994][0] - o.mean()) / o.std(ddof=1))
# Spatial structure: share of cells where 1994 LCL factor is below every other year.
yrs, c = cubes[("proxy", "lcl")]
rec = c[yrs == 1994][0] < np.delete(c, np.where(yrs == 1994)[0], axis=0).min(axis=0)
res["share_cells_1994_record_low_lcl"] = float(rec.mean())
ratio = c[yrs == 1994][0] / np.delete(c, np.where(yrs == 1994)[0], axis=0).mean(axis=0)
res["lcl_ratio_1994_vs_mean"] = {"median": float(np.median(ratio)), "p10": float(np.percentile(ratio, 10)),
                                 "p90": float(np.percentile(ratio, 90))}
# Daily-max factor ceiling: lcl term max is 2 per day, so an annual sum bounds days with a value.
res["lcl_annual_sum_max_cell_1994"] = float(c[yrs == 1994][0].max())
# Ingest logs on disk
logs = {}
for p in list((s1lib.ROOT / "logs").rglob("*.log")):
    try:
        txt = p.read_text(errors="replace")
    except OSError:
        continue
    lines = [ln for ln in txt.splitlines() if re.search(r"\b1994\b", ln)]
    if lines:
        logs[str(p.relative_to(s1lib.ROOT))] = {"n_lines_1994": len(lines),
                                               "retry_or_error": [ln for ln in lines if re.search(r"retry|fail|error|implausible|mask|skip", ln, re.I)][:20],
                                               "sample": lines[:30]}
res["logs"] = logs
dump(out / "lcl_1994_investigation.json", res)
print(json.dumps({k: v for k, v in res.items() if k != "logs"}, indent=1))
print(json.dumps({k: {"n": v["n_lines_1994"], "err": v["retry_or_error"][:5], "sample": v["sample"][:14]} for k, v in logs.items()}, indent=1))
