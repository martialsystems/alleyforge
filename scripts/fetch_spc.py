#!/usr/bin/env python3
"""Download SPC actual-tornado CSV into data/raw/."""

from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from convective_evt.config import DATA_RAW, SPC_CSV, SPC_URL  # noqa: E402


def main() -> None:
    DATA_RAW.mkdir(parents=True, exist_ok=True)
    if SPC_CSV.exists() and SPC_CSV.stat().st_size > 100_000:
        print(f"already present: {SPC_CSV} ({SPC_CSV.stat().st_size} bytes)")
        return
    print(f"fetch {SPC_URL}")
    req = urllib.request.Request(SPC_URL, headers={"User-Agent": "convective-evt-stage0"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        payload = resp.read()
    if len(payload) < 10_000 or b"," not in payload[:200]:
        raise RuntimeError("SPC download does not look like a CSV")
    SPC_CSV.write_bytes(payload)
    print(f"wrote {SPC_CSV} ({len(payload)} bytes)")


if __name__ == "__main__":
    main()
