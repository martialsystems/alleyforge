"""SPC loader accepts the official header names."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from convective_evt.spc import load_spc


def test_load_minimal_csv(tmp_path: Path) -> None:
    p = tmp_path / "t.csv"
    p.write_text(
        "om,yr,mo,dy,date,time,tz,st,stf,stn,mag,inj,fat,loss,closs,slat,slon,elat,elon,len,wid\n"
        "1,1990,5,3,1990-05-03,18:00:00,3,OK,40,1,2,0,0,0,0,35.5,-97.5,35.6,-97.4,5,100\n"
        "2,1990,5,3,1990-05-03,19:00:00,3,AR,5,1,1,0,0,0,0,34.8,-92.2,34.9,-92.1,4,80\n"
        "3,1990,5,4,1990-05-04,12:00:00,3,XX,1,1,-9,0,0,0,0,0,0,0,0,0,0\n"
    )
    recs = load_spc(p)
    assert len(recs) == 2
    assert recs[0].lon == -97.5
    assert recs[1].mag == 1.0
