# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""NARR-true STP uses gpm AGL and spliced 10 m wind."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.narr_stp import convective_day_id, month_time_slices
from convective_evt.stage_b.config import StageBConfig
from convective_evt.stage_b.narr_true import (
    _load_daily,
    _nc_readable,
    months_already_in_daily,
    narr_true_path,
    prefer_http,
    process_year,
    stp_from_narr_true,
)


def test_stp_from_narr_true_finite_column() -> None:
    # (t, lev, y, x): clockwise veering so Bunkers RM SRH is positive.
    hgt = np.array([500.0, 1500.0, 6500.0], dtype=np.float64).reshape(1, 3, 1, 1)
    u = np.array([0.0, 10.0, 22.0], dtype=np.float64).reshape(1, 3, 1, 1)
    v = np.array([10.0, 6.0, 0.0], dtype=np.float64).reshape(1, 3, 1, 1)
    z_sfc = np.array([[400.0]])
    one = np.ones((1, 1, 1), dtype=np.float64)
    stp = stp_from_narr_true(
        cape=1500.0 * one,
        cin=-10.0 * one,
        t2=295.0 * one,
        td2=290.0 * one,
        u10=1.0 * one,
        v10=0.0 * one,
        u=u,
        v=v,
        hgt=hgt,
        z_sfc=z_sfc,
    )
    assert stp.shape == (1, 1, 1)
    assert np.isfinite(stp).all()
    masked = stp_from_narr_true(
        cape=1500.0 * one,
        cin=-80.0 * one,
        t2=295.0 * one,
        td2=290.0 * one,
        u10=1.0 * one,
        v10=10.0 * one,
        u=u,
        v=v,
        hgt=hgt,
        z_sfc=z_sfc,
    )
    assert float(masked.ravel()[0]) == 0.0


def test_months_already_in_daily_skips_complete_months_only() -> None:
    hours = 1569072.0 + 3.0 * np.arange(2920)
    dummy = np.zeros((2, 2), dtype=np.float64)
    daily: dict[int, np.ndarray] = {}
    for month, i0, i1 in month_time_slices(hours):
        if month > 6:
            break
        for did in convective_day_id(hours[i0:i1]):
            daily[int(did)] = dummy
    assert months_already_in_daily(daily, hours) == {1, 2, 3, 4, 5, 6}
    last_june = max(
        int(d)
        for month, i0, i1 in month_time_slices(hours)
        if month == 6
        for d in convective_day_id(hours[i0:i1])
    )
    del daily[last_june]
    assert 6 not in months_already_in_daily(daily, hours)
    assert months_already_in_daily({}, hours) == set()


def test_nc_readable_rejects_garbage(tmp_path: Path) -> None:
    junk = tmp_path / "vwnd.200507.nc"
    junk.write_bytes(b"not-netcdf")
    assert _nc_readable(junk) is False


def test_prefer_http_reads_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ALLEYFORGE_NARR_HTTP", raising=False)
    assert prefer_http() is False
    monkeypatch.setenv("ALLEYFORGE_NARR_HTTP", "1")
    assert prefer_http() is True
    monkeypatch.setenv("ALLEYFORGE_NARR_HTTP", "yes")
    assert prefer_http() is True


def test_process_year_skips_existing_annual(tmp_path: Path) -> None:
    dest = narr_true_path(tmp_path, 1979)
    np.savez_compressed(dest, annual=np.zeros((2, 2)))
    cfg = StageBConfig(narr_true_annual_dir=tmp_path)
    assert process_year(1979, cfg=cfg) == dest


def test_real_2003_checkpoint_skips_jan_jun() -> None:
    ckpt = (
        Path(__file__).resolve().parents[1]
        / "outputs"
        / "stage_b"
        / "narr_true_stp_annual"
        / "narr_true_daily_2003.npz"
    )
    if not ckpt.is_file():
        pytest.skip("2003 daily checkpoint not on disk")
    blob = np.load(ckpt)
    daily = {int(k): blob["slabs"][i] for i, k in enumerate(blob["keys"])}
    origin = np.datetime64("1800-01-01T00:00", "h")
    start = np.datetime64("2003-01-01T00:00", "h")
    hours0 = int((start - origin) / np.timedelta64(1, "h"))
    hours = hours0 + 3.0 * np.arange(365 * 8)
    done = months_already_in_daily(daily, hours)
    assert done == {1, 2, 3, 4, 5, 6}
    loaded = _load_daily(ckpt)
    assert len(loaded) == len(daily)
    first = next(iter(loaded))
    assert loaded[first].shape == daily[first].shape
