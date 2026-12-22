# Copyright (c) 2026 Martial Systems LLC. SPDX-License-Identifier: LicenseRef-MITNC-1.0
"""Sprint 2 step 1: download IGRA2 por files, keep 00 UTC 1980-2017, apply the station rule (prereg s4)."""
from __future__ import annotations

import json
import sys
import time
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import numpy as np

import s2lib as L


def fetch(sid: str) -> int:
    dest = L.RAW / f"{sid}-data.txt.zip"
    for attempt in range(5):
        try:
            if dest.exists() and zipfile.is_zipfile(dest):
                return dest.stat().st_size
            tmp = dest.with_suffix(".part")
            with urllib.request.urlopen(L.IGRA_URL.format(sid=sid), timeout=120) as r, open(tmp, "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            tmp.replace(dest)
        except Exception as exc:  # noqa: BLE001
            print(f"{sid} retry {attempt + 1}: {exc}", flush=True)
            time.sleep(2 ** attempt)
    raise RuntimeError(f"{sid} download failed")


def parse_one(sid: str) -> dict:
    rec = L.parse_igra(sid)
    np.savez_compressed(L.INTERIM / "igra" / f"{sid}.npz", **rec)
    return {"id": sid, "n_00z": int(len(rec["dates"])), "years": L.availability(rec)}


def main() -> int:
    (L.INTERIM / "igra").mkdir(parents=True, exist_ok=True)
    L.LOGS.mkdir(parents=True, exist_ok=True)
    cands = L.prescreen()
    print(f"prescreened {len(cands)} stations", flush=True)
    with ThreadPoolExecutor(4) as ex:
        sizes = dict(zip([c["id"] for c in cands], ex.map(fetch, [c["id"] for c in cands])))
    print(f"downloaded {sum(sizes.values()) / 1e9:.2f} GB", flush=True)
    with ProcessPoolExecutor(8) as ex:
        parsed = {p["id"]: p for p in ex.map(parse_one, [c["id"] for c in cands])}
    rows = []
    for c in cands:
        p = parsed[c["id"]]
        nq = sum(v["qualifies"] for v in p["years"].values())
        nsound = sum(v["n_reach500"] for v in p["years"].values() if v["qualifies"])
        rows.append({**c, "side": L.side(c["lon"]), "zip_bytes": sizes[c["id"]], "n_00z": p["n_00z"],
                     "qualifying_years": nq, "qualifying_soundings": nsound, "eligible": nq >= 34,
                     **L.metadata_events(c["id"]), "years": p["years"]})
    sel = {}
    for s in ("west", "east"):
        el = sorted([r for r in rows if r["side"] == s and r["eligible"]],
                    key=lambda r: (-r["qualifying_soundings"], r["id"]))
        sel[s] = [r["id"] for r in el[:15]]
    out = {"schema": "alleyforge.sprint2.stations", "rule": "00Z sounding reaching 500 hPa on >=80% of days in >=34 of 38 years; max 15 per side by qualifying soundings",
           "download_bytes": int(sum(sizes.values())), "selected": sel,
           "status": {s: ("UNAVAILABLE" if len(v) < 6 else "below_10" if len(v) < 10 else "ok") for s, v in sel.items()},
           "stations": rows}
    s1 = L.s1lib
    s1.dump(L.LOGS / "stations.json", out)
    print(json.dumps({k: out[k] for k in ("selected", "status", "download_bytes")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
