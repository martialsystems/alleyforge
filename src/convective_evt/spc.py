"""Load SPC actual-tornado CSV (one row per tornado)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class TornadoRecord:
    year: int
    month: int
    day: int
    mag: float
    lat: float
    lon: float


def load_spc(path: Path) -> list[TornadoRecord]:
    rows: list[TornadoRecord] = []
    with path.open(newline="", encoding="utf-8", errors="replace") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            raise ValueError(f"empty SPC file: {path}")
        fields = {name.lower(): name for name in reader.fieldnames}
        yr_k = _pick(fields, "yr", "year")
        mo_k = _pick(fields, "mo", "month")
        dy_k = _pick(fields, "dy", "day")
        mag_k = _pick(fields, "mag")
        lat_k = _pick(fields, "slat", "lat")
        lon_k = _pick(fields, "slon", "lon")
        for raw in reader:
            try:
                rec = TornadoRecord(
                    year=int(float(raw[yr_k])),
                    month=int(float(raw[mo_k])),
                    day=int(float(raw[dy_k])),
                    mag=float(raw[mag_k]),
                    lat=float(raw[lat_k]),
                    lon=float(raw[lon_k]),
                )
            except (KeyError, ValueError, TypeError):
                continue
            if rec.mag < 0:
                continue
            if not (-130.0 <= rec.lon <= -60.0 and 20.0 <= rec.lat <= 55.0):
                continue
            rows.append(rec)
    if not rows:
        raise ValueError(f"no usable tornado rows in {path}")
    return rows


def in_window(records: list[TornadoRecord], year0: int, year1: int) -> list[TornadoRecord]:
    return [r for r in records if year0 <= r.year <= year1]


def ef1_plus(records: list[TornadoRecord]) -> list[TornadoRecord]:
    return [r for r in records if r.mag >= 1.0]


def years_lats_lons(records: list[TornadoRecord]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    return (
        np.array([r.year for r in records], dtype=np.int32),
        np.array([r.lat for r in records], dtype=np.float64),
        np.array([r.lon for r in records], dtype=np.float64),
    )


def _pick(fields: dict[str, str], *names: str) -> str:
    for n in names:
        if n in fields:
            return fields[n]
    raise KeyError(f"missing columns {names} in {sorted(fields)}")
