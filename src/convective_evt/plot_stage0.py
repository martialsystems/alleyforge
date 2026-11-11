"""Maps and outbreak diagnostic for Stage 0."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from convective_evt.config import MERIDIAN, OUTPUTS


def plot_slope_map(npz_path: Path, title: str, png_path: Path) -> None:
    data = np.load(npz_path)
    lons, lats, slopes = data["lons"], data["lats"], data["slopes"]
    fig, ax = plt.subplots(figsize=(8.2, 5.2))
    vmax = np.nanpercentile(np.abs(slopes), 98)
    vmax = max(float(vmax), 1e-6)
    mesh = ax.pcolormesh(
        lons, lats, slopes, cmap="RdBu_r", vmin=-vmax, vmax=vmax, shading="nearest"
    )
    ax.axvline(MERIDIAN, color="k", lw=0.8, ls="--")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title(title)
    ax.set_aspect("equal")
    fig.colorbar(mesh, ax=ax, label="Theil-Sen slope (tornadoes / year)")
    fig.tight_layout()
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=140)
    plt.close(fig)


def write_default_maps(out_dir: Path = OUTPUTS) -> None:
    plot_slope_map(
        out_dir / "report_slopes_all.npz",
        "Theil-Sen slope of annual tornado counts, 1979-2017 (all ratings)",
        out_dir / "theil_sen_reports_all.png",
    )
    plot_slope_map(
        out_dir / "report_slopes_ef1_plus.npz",
        "Theil-Sen slope of annual tornado counts, 1979-2017 (EF1+)",
        out_dir / "theil_sen_reports_ef1.png",
    )
    stp = out_dir / "stp_slopes.npz"
    if stp.exists():
        plot_stp_map(stp, out_dir / "theil_sen_stp.png")


def plot_stp_map(npz_path: Path, png_path: Path) -> None:
    data = np.load(npz_path)
    lons, lats, slopes = data["lons"], data["lats"], data["slopes"]
    fig, ax = plt.subplots(figsize=(8.2, 5.2))
    vmax = np.nanpercentile(np.abs(slopes), 98)
    vmax = max(float(vmax), 1e-6)
    mesh = ax.pcolormesh(
        lons, lats, slopes, cmap="RdBu_r", vmin=-vmax, vmax=vmax, shading="nearest"
    )
    ax.axvline(MERIDIAN, color="k", lw=0.8, ls="--")
    ax.set_xlabel("Longitude")
    ax.set_ylabel("Latitude")
    ax.set_title("Theil-Sen slope of annual accumulated diurnal-max STP, 1979-2017 (NARR)")
    ax.set_aspect("equal")
    fig.colorbar(mesh, ax=ax, label="Theil-Sen slope (STP / year)")
    fig.tight_layout()
    png_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(png_path, dpi=140)
    plt.close(fig)
