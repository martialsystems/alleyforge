# The 1994 proxy LCL anomaly (sprint 1 follow-up)

Written 9 Nov 2026 (CST). Local files only; no data downloaded. Script:
`scripts/research/sprint1/07_lcl_1994.py`, output `lcl_1994_investigation.json`.

## What the files show

- Only the proxy LCL factor is anomalous in 1994. Box-mean annual sums: east 608.8
  against 650.7 in other years (z = -6.53; other years' range 631.0-662.2); west
  455.0 against 501.4 (z = -2.41).
- The other proxy factors that come from the same monthly fetch are normal in 1994:
  CAPE z = +0.55 W / -0.78 E, SRH +0.15 / -0.54, BWD +0.35 / -0.30. Proxy STP
  z = +0.70 / -0.62.
- ERA5's LCL factor in 1994 is normal (z = +0.08 W / +1.05 E).
- 51.7% of cells have their record-low LCL factor in 1994. The median cell is at
  0.923 of its own mean (p10 0.859, p90 0.961), so the drop is broad, not a few
  bad cells.
- The local logs show no retries or errors for 1994. `stp_run.log` has full time
  counts for all twelve months (248/224/240 steps). The proxy term-split run's own
  log is not among the local files.

## Cause, as far as local files allow

Missing hours are ruled out: a short month would lower CAPE, SRH and BWD as well,
since all four factors are computed from the same fetch and time slice. The drop is
confined to the term computed from NARR 2 m air temperature and 2 m dewpoint
(`lcl_height_m(air, dpt)`), and ERA5 shows no matching dry year. So the anomaly sits
in the NARR `air.2m`/`dpt.2m` input for 1994: either those fields as NARR serves
them or the OpenDAP ingest of them. Telling those two apart needs the raw 1994 2 m
fields, which this task was not allowed to download.

**Not patched.** The cause is located but not clear enough to correct, so the
products and results stay as they were.

## Effect on C1

Dropping 1994 and re-standardising: `lcl_east` step 1.61 -> 1.65 (unchanged in
substance); `lcl_west` 0.32 -> 0.18 (already not passing, q = 0.084). CAPE steps
move by less than 0.01. Without re-standardising, `lcl_east` is 1.40.
