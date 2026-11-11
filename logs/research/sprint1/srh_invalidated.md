# SRH sign fix: which logged results are now invalid

Written 9 Nov 2026 (CST) on branch `research/sprint1-fixes`. Copyright (c) 2026 Martial Systems LLC.

## The fix

`stage_b.layers.srh_layer` summed `(r_i x r_{i+1}) . k`, the negative of the
Davies-Jones (1990) storm-relative helicity that MetPy and the STP literature use.
It now sums `(r_{i+1} x r_i) . k`. On the standard veering test profile it returns
+160.0 m2/s2 (was -160.0). `tests/test_srh_sign.py` checks the sign, a backing
profile and agreement with `metpy.calc.storm_relative_helicity` (within 1 m2/s2).

The stored products were not regenerated. Every product built through `srh_layer`
before this commit carries the wrong SRH sign. Because `stp_factor_fields` clips the SRH term at zero
(`max(SRH, 0) / 150`), a flipped sign does not just negate STP: it zeroes the SRH
term wherever the true helicity is positive, which is most right-moving environments.

## Invalid until rebuilt

| Item | Path | Why |
|---|---|---|
| ERA5 true-STP annual grids | `outputs/stage_b/era5_stp_annual/` | SRH from `srh_layer` |
| NARR-true STP annual grids | `outputs/stage_b/narr_true_stp_annual/` | SRH from `srh_layer` |
| ERA5 SRH term split | `outputs/stage_b/term_split/era5_srh_*.npz` (39 files) | SRH from `srh_layer` |
| ERA5 STP term-split products built from them | `outputs/stage_b/term_split/era5_*` combined STP | uses the SRH term |
| Three-way sign comparison | `logs/stage_b/three_way_sign.json` (era5_true, narr_true) | compares wrong-sign products |
| ERA5 sign diagnosis | `logs/stage_b/era5_sign_diagnosis.json` (ERA5 parts) | diagnoses a wrong-sign product |
| Stage B report and table | `logs/stage_b/stage_b_report.json`, `logs/stage_b/TABLE2.md` (ERA5 / NARR-true rows) | built on the above |
| Sprint 1 C4 | `logs/research/sprint1/c4_results.json` | uses ERA5 true STP; it was already UNAVAILABLE (gate r = 0.498) and stays unusable until rebuilt |

## Not affected

- The NARR proxy products (`stp_run`, `outputs/stage_b/term_split/proxy_*`): they
  use NARR's own `hlcy` field, not `srh_layer`.
- Sprint 1 C1: it uses only the CAPE and LCL factors.
- Sprint 1 C2: it scores reports against the proxy STP.

## What the fix does not settle

Even with the right sign, true STP will not match proxy STP in scale. The proxy puts
0-3 km helicity into a term normalised for 0-1 km. The sign bug contributes to the
scale gap; it does not explain all of it.
