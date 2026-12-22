#!/usr/bin/env python3
# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Build the figures for the AlleyForge methods paper.

Reads only committed results files:
  logs/research/sprint2/results.json        (Figures A and B)
  logs/research/sprint1/c2_results.json     (Figure C, pre-registered)
  logs/research/sprint1/c2_posthoc_results.json (Figure C, post-hoc)
and writes PNGs to docs/alleyforge_methods_paper_files/. No network, deterministic.
Fails loudly (non-zero exit) if any expected key is missing or inconsistent.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT_DIR = REPO / "docs" / "alleyforge_methods_paper_files"
SPRINT2_RESULTS = REPO / "logs" / "research" / "sprint2" / "results.json"
C2_RESULTS = REPO / "logs" / "research" / "sprint1" / "c2_results.json"
C2_POSTHOC = REPO / "logs" / "research" / "sprint1" / "c2_posthoc_results.json"

DPI = 200
WIDTH_IN = 7.2
BREAK_LINE = 2002.5
COLORS = {"west": "#1f4e8c", "east": "#8c1f1f"}

plt.rcParams.update(
    {
        "font.family": "serif",
        "font.serif": ["DejaVu Serif"],
        "font.size": 8,
        "axes.titlesize": 8,
        "axes.labelsize": 8,
        "xtick.labelsize": 7,
        "ytick.labelsize": 7,
        "legend.fontsize": 7,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "svg.hashsalt": "alleyforge",
    }
)
# Fixed metadata so repeated runs produce identical PNG bytes.
PNG_META = {"Software": None}


class FigureDataError(RuntimeError):
    """Raised when a results file does not have the expected structure."""


def _load(path: Path) -> dict:
    if not path.is_file():
        raise FigureDataError(f"missing results file: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _get(d: dict, keys: list[str], src: Path):
    cur = d
    for i, k in enumerate(keys):
        if not isinstance(cur, dict) or k not in cur:
            raise FigureDataError(f"{src.name}: missing key path {'/'.join(keys[: i + 1])}")
        cur = cur[k]
    return cur


def _sprint2_root(path: Path) -> dict:
    data = _load(path)
    # Accept either a top-level object or one wrapped under "result".
    root = data["result"] if isinstance(data.get("result"), dict) else data
    if root.get("schema", "alleyforge.sprint2.igra_results") != "alleyforge.sprint2.igra_results":
        raise FigureDataError(f"{path.name}: unexpected schema {root.get('schema')!r}")
    return root


def _fmt_p(p: float) -> str:
    if not np.isfinite(p):
        raise FigureDataError(f"non-finite p-value {p!r}")
    if p < 0.001:
        mant, exp = f"{p:.1e}".split("e")
        return f"{mant}$\\times$10$^{{{int(exp)}}}$"
    return f"{p:.2g}"


def _trend_block(block: dict, name: str, src: Path) -> dict:
    series = _get(block, ["series"], src)
    if not isinstance(series, dict) or not series:
        raise FigureDataError(f"{src.name}: {name}/series is empty or not a dict")
    years = np.array(sorted(int(y) for y in series), dtype=float)
    vals = np.array([float(series[str(int(y))]) for y in years], dtype=float)
    if not np.all(np.isfinite(vals)):
        raise FigureDataError(f"{src.name}: {name}/series has non-finite values")
    slope = float(_get(block, ["theil_sen", "slope_per_year"], src))
    ci = _get(block, ["theil_sen", "ci95"], src)
    if not (isinstance(ci, list) and len(ci) == 2):
        raise FigureDataError(f"{src.name}: {name}/theil_sen/ci95 malformed")
    p = float(_get(block, ["mk_hamed_rao", "p"], src))
    _get(block, ["pettitt", "first_year_after_break"], src)
    _get(block, ["pettitt", "p_approx"], src)
    return {"years": years, "vals": vals, "slope": slope, "p": p}


def _draw_trend_panel(ax, tb: dict, side: str, label: str, ylabel: str | None) -> None:
    years, vals, b = tb["years"], tb["vals"], tb["slope"]
    ax.bar(years, vals, width=0.8, color=COLORS[side], linewidth=0)
    intercept = float(np.median(vals - b * years))
    t = np.array([years.min() - 0.5, years.max() + 0.5])
    ax.plot(t, intercept + b * t, color="black", linewidth=1.2)
    ax.axhline(0.0, color="0.5", linewidth=0.6)
    ax.axvline(BREAK_LINE, color="black", linestyle=":", linewidth=0.9)
    ax.set_xlim(years.min() - 1, years.max() + 1)
    ax.set_title(f"{label} {side}: slope {b:+.2f}/yr, MK p = {_fmt_p(tb['p'])}")
    if ylabel:
        ax.set_ylabel(ylabel)
    ax.set_xlabel("Year")


def _save(fig, name: str) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / name
    fig.savefig(path, dpi=DPI, metadata=PNG_META)
    plt.close(fig)
    return path


def fig_srh_series() -> Path:
    root = _sprint2_root(SPRINT2_RESULTS)
    fig, axes = plt.subplots(1, 2, figsize=(WIDTH_IN, 2.8), sharey=True, constrained_layout=True)
    for ax, side in zip(axes, ("west", "east")):
        key = f"srh_{side}_narr"
        block = _get(root, ["secondary_srh", key], SPRINT2_RESULTS)
        tb = _trend_block(block, f"secondary_srh/{key}", SPRINT2_RESULTS)
        ylabel = "NARR - obs SRH (m$^2$ s$^{-2}$)" if side == "west" else None
        _draw_trend_panel(ax, tb, side, "SRH 0-1 km", ylabel)
    return _save(fig, "fig_srh_series.png")


def fig_sprint2_primary() -> Path:
    root = _sprint2_root(SPRINT2_RESULTS)
    rows = (
        ("cape", "SBCAPE", "NARR - obs SBCAPE (J kg$^{-1}$)"),
        ("lcl", "LCL", "NARR - obs LCL (m)"),
    )
    fig, axes = plt.subplots(2, 2, figsize=(WIDTH_IN, 5.2), sharey="row", constrained_layout=True)
    for r, (var, label, ylabel) in enumerate(rows):
        for c, side in enumerate(("west", "east")):
            key = f"{var}_{side}_narr"
            block = _get(root, ["primary", key], SPRINT2_RESULTS)
            tb = _trend_block(block, f"primary/{key}", SPRINT2_RESULTS)
            _draw_trend_panel(axes[r, c], tb, side, label, ylabel if c == 0 else None)
    return _save(fig, "fig_sprint2_primary.png")


def _c2_scores(path: Path, schema: str, decision_key: str) -> dict:
    """EF1+ 2018-2025 SS and 95% CI per side, cross-checked against the decision block."""
    data = _load(path)
    if data.get("schema") != schema:
        raise FigureDataError(f"{path.name}: expected schema {schema!r}, found {data.get('schema')!r}")
    decision = _get(data, [decision_key], path)
    rule = str(decision.get("rule", ""))
    if "EF1+ 2018-2025" not in rule:
        raise FigureDataError(f"{path.name}: {decision_key}/rule does not name EF1+ 2018-2025: {rule!r}")
    out = {}
    for side in ("west", "east"):
        cell = _get(data, ["ef1_plus", "2018_2025", side], path)
        ss = float(_get(cell, ["SS"], path))
        ci = _get(cell, ["ci95"], path)
        if not (isinstance(ci, list) and len(ci) == 2):
            raise FigureDataError(f"{path.name}: ef1_plus/2018_2025/{side}/ci95 malformed")
        lo, hi = float(ci[0]), float(ci[1])
        d_ss = float(_get(decision, [f"SS_{side}"], path))
        d_ci = _get(decision, [f"ci_{side}"], path)
        if not (np.isclose(ss, d_ss, rtol=0, atol=1e-12)
                and np.allclose([lo, hi], [float(x) for x in d_ci], rtol=0, atol=1e-12)):
            raise FigureDataError(
                f"{path.name}: ef1_plus/2018_2025/{side} disagrees with {decision_key}; "
                "cannot tell which is the primary score"
            )
        if not (lo <= ss <= hi):
            raise FigureDataError(f"{path.name}: {side} SS {ss} outside its CI [{lo}, {hi}]")
        out[side] = (ss, lo, hi)
    return out


def fig_sprint1_c2_skill() -> Path:
    pre = _c2_scores(C2_RESULTS, "alleyforge.sprint1.c2", "primary_decision")
    post = _c2_scores(C2_POSTHOC, "alleyforge.sprint1.c2_posthoc", "decision")
    series = (
        ("Pre-registered (median-anchored)", pre, "o", -0.12, "black"),
        ("Post-hoc (mean-anchored)", post, "s", 0.12, "0.55"),
    )
    sides = ("west", "east")
    fig, ax = plt.subplots(figsize=(WIDTH_IN, 3.0), constrained_layout=True)
    ax.axhline(0.0, color="0.4", linewidth=0.8)
    for label, scores, marker, dx, color in series:
        x = np.arange(len(sides)) + dx
        ss = np.array([scores[s][0] for s in sides])
        lo = np.array([scores[s][1] for s in sides])
        hi = np.array([scores[s][2] for s in sides])
        ax.errorbar(x, ss, yerr=[ss - lo, hi - ss], fmt=marker, color=color, ecolor=color,
                    markersize=5, capsize=3, linewidth=1.0, label=label)
    ax.set_xticks(np.arange(len(sides)))
    ax.set_xticklabels(["West", "East"])
    ax.set_xlim(-0.6, len(sides) - 0.4)
    ax.set_ylabel("MSE skill score vs climatology")
    ax.legend(frameon=False, loc="upper left")
    return _save(fig, "fig_sprint1_c2_skill.png")


def main() -> int:
    try:
        paths = [fig_srh_series(), fig_sprint2_primary(), fig_sprint1_c2_skill()]
    except FigureDataError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    for p in paths:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())
