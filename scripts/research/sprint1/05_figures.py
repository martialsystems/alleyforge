# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 1 report figures from logs/research/sprint1 outputs (no recomputation)."""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

src = Path(sys.argv[1]); dst = Path(sys.argv[2]); dst.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})

a = np.load(src / "c2_arrays.npz")
yl = a["year_list"]
fig, axs = plt.subplots(1, 2, figsize=(9, 3.2), sharex=True)
for ax, h in zip(axs, ("west", "east")):
    ax.axvspan(2017.5, 2025.5, color="#eee")
    ax.plot(yl, a[f"{h}_series"], "o-", ms=3, lw=1, color="#123d7a", label="observed (smoothed EF1+)")
    ax.plot(yl, a[f"{h}_trend"], "-", color="#7a1f1f", lw=1.4, label="trend forecast (mean of per-cell Theil-Sen fits, 1979-2017)")
    ax.axhline(float(a[f"{h}_clim"]), color="#555", ls="--", lw=1, label="1979-2017 mean")
    ax.set_title(f"{h.capitalize()} of 95°W"); ax.set_xlabel("year")
axs[0].set_ylabel("mean smoothed reports per 1° cell"); axs[0].legend(fontsize=7, loc="upper left")
fig.tight_layout(); fig.savefig(dst / "fig_c2.png", dpi=160); plt.close(fig)

c1 = json.loads((src / "c1_results.json").read_text())
yrs = np.arange(1980, 2018)
fig, axs = plt.subplots(2, 2, figsize=(9, 5.2), sharex=True)
for ax, key in zip(axs.ravel(), ("cape_west", "cape_east", "lcl_west", "lcl_east")):
    d = np.array(c1["series"][key]["D"]); t = c1["tests"][key]
    ax.bar(yrs, d, color=np.where(yrs >= 2003, "#7a1f1f", "#123d7a"), width=0.8)
    for lo, hi in ((1980, 2002), (2003, 2017)):
        m = (yrs >= lo) & (yrs <= hi); ax.hlines(d[m].mean(), lo - 0.4, hi + 0.4, color="k", lw=1.2)
    ax.axvline(2002.5, color="k", ls=":", lw=1)
    ax.set_title(f"{key.replace('_', ', ')}: Δ={t['delta_2003']:+.2f} SD, p={t['p_block_bootstrap']:.4f}, q={t['bh_q']:.4f}", fontsize=8.5)
    ax.axhline(0, color="#999", lw=0.6)
for ax in axs[:, 0]: ax.set_ylabel("D = z(proxy) − z(ERA5)")
fig.tight_layout(); fig.savefig(dst / "fig_c1.png", dpi=160); plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(9, 3.0), sharex=True)
for ax, key in zip(axs, ("cape_east", "lcl_east")):
    s = c1["series"][key]
    for name, col in (("proxy", "#123d7a"), ("era5", "#7a1f1f")):
        x = np.array(s[name]); ax.plot(yrs, (x - x.mean()) / x.std(ddof=1), "o-", ms=2.5, lw=1, color=col, label=f"{'NARR proxy' if name == 'proxy' else 'ERA5'}")
    ax.axvline(2002.5, color="k", ls=":", lw=1); ax.set_title(key.replace("_", ", ") + " (standardised box mean)", fontsize=8.5)
axs[0].legend(fontsize=7); fig.tight_layout(); fig.savefig(dst / "fig_c1_series.png", dpi=160); plt.close(fig)
print("figures ok")
