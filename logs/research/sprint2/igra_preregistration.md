# Sprint 2 pre-registration: is the 95°W dipole a reanalysis artifact? A radiosonde test

Copyright (c) 2026 Martial Systems LLC. All rights reserved.

- Written: 9 November 2026, evening (CST), before any IGRA data was downloaded,
  opened or inspected for this test. No sprint 2 data is on any machine yet.
- Fixed by: the git commit that adds this file, its sha256 (in
  `igra_preregistration.sha256`) and an OpenTimestamps proof
  (`igra_preregistration.md.ots`).
- Disclosure: this plan was written by the same automated analysis process that will
  run the analysis, and reviewed by Sam (Martial Systems LLC) before it was fixed. It
  is not an independent pre-registration. Changes after the commit must be listed
  as deviations in the results, with reasons, and cannot change the primary decision.

## 1. Question

Sprint 1 found a step near 2003 in NARR-proxy minus ERA5 for the CAPE and LCL factors
(C1 PARTIAL). That cannot tell which reanalysis drifted. Radiosondes are an
independent reference. The question is whether NARR minus observations, at the same
places and times, shows a trend or step with the sign that would create the 95°W STP
dipole, while ERA5 minus observations does not.

## 2. Literature check (short)

- Gensini, Mote and Brooks (2014, J. Appl. Meteor. Climatol., doi
  10.1175/JAMC-D-13-0263.1) compared NARR severe-weather parameters with soundings and
  found biases, notably in CAPE and the near-surface fields. It is a bias study, not a
  trend study, and does not test the 95°W split.
- Taszarek et al. (2021, J. Climate, JCLI-D-20-0484) compared ERA5 and MERRA-2
  convective parameters with rawinsondes over Europe and North America. NARR and the
  95°W dipole are not their subject.
- Searches on 9 Nov 2026 found no prior test of whether the NARR 95°W STP dipole
  follows from NARR-minus-sounding drift. This is a limited search; a missed paper
  will be reported if found.

## 3. Data (downloads need Sam's separate approval)

- IGRA2 (NOAA NCEI) derived and sounding files for the selected stations.
- NARR 3-hourly fields matching the sprint 1 proxy: `cape`, `air.2m`, `dpt.2m`, and
  3D winds for true SRH.
- ERA5 single-level 2 m temperature and dewpoint, CAPE, and pressure-level winds.
- Period: 1980-2017. Time: 00 UTC only (late afternoon/evening local, the convective
  time of day). 12 UTC is not used.

## 4. Stations (rule fixed now; the list is decided by the rule)

- Domain: 28-48°N. West group: 95-110°W. East group: 80-95°W.
- Eligible: IGRA2 stations with a 00 UTC sounding reaching at least 500 hPa on at least
  80% of days in at least 34 of the 38 years.
- If more than 15 qualify on a side, keep the 15 with the most qualifying soundings.
  If fewer than 10 qualify on a side, report that and run with what qualifies; below
  6 on a side, the test is UNAVAILABLE.
- Candidate list (for checking against the IGRA2 station list, not a commitment):
  West: DDC 72451, AMA 72363, OUN 72357, TOP 72456, LBF 72562, OAX 72558, ABR 72659,
  BIS 72764, DNR 72469, ABQ 72365, MAF 72265, FWD 72249, DRT 72261, RAP 72662.
  East: SGF 72440, LZK 72340, SHV 72248, LCH 72240, JAN 72235, BMX 72230, FFC 72215,
  ILX 74560, DVN 74455, MPX 72649, GRB 72645, DTX 72632, ILN 72426, BNA 72327,
  TLH 72214, PIT 72520, LIX 72233.
- Station moves and identifier changes listed in IGRA2 metadata are logged per station
  and enter the models in section 7 as known breaks.

## 5. Parameters (all computed with MetPy, same code for observations and reanalyses)

- SBCAPE and SBLCL height (m AGL). MUCAPE as well, because ERA5's CAPE is a
  most-unstable-style quantity; the primary CAPE comparison uses SBCAPE for NARR and
  MUCAPE for ERA5, each against the matching observed quantity.
- SRH 0-1 km with the Bunkers right-mover storm motion, MetPy
  `storm_relative_helicity` (Davies-Jones sign, positive for a veering profile).
- STP factor forms as in sprint 1: CAPE/1500, (2000 - LCL)/1000 clipped to [0, 1].
- Soundings with fewer than 6 levels below 3 km, or with surface pressure missing, are
  dropped for that parameter. The same matched time is then dropped from the
  reanalyses.

## 6. Matching and series

- Reanalyses are taken at the grid point nearest each station, at the sounding's
  nominal 00 UTC. NARR 3D and ERA5 pressure-level profiles are built to the same levels
  as the observed sounding's mandatory levels plus the surface.
- For each station-year: the annual mean of (reanalysis minus observation) for each
  parameter, using matched pairs only. A station-year with fewer than 120 matched
  pairs is missing.
- Regional series: the mean across stations on each side, after removing each
  station's own 1980-2017 mean (anomalies), so station drop-outs do not create steps.

## 7. Tests

Primary family (8 tests): CAPE and LCL, west and east, NARR and ERA5, each on the
regional (reanalysis minus observation) series.

- Trend: Mann-Kendall with the Hamed-Rao variance correction; if the correction factor
  is 0 or negative, the original variance is used and the TFPW p is reported beside it.
  Theil-Sen slope with a 95% interval.
- Step: Pettitt test and the difference of means at 2003; circular moving-block
  bootstrap (block 5 years, 10,000 resamples, seed 20261109) for the step p.
- Multiple testing: Benjamini-Hochberg across the 8 trend p values, FDR q = 0.10.
- Model choice per series by BIC = n ln(RSS/n) + k ln(n) among: constant; step at
  2003; linear trend; step at 2003 plus trend; each of these plus a radiosonde-system
  dummy (below). A model counts as preferred only if its BIC is at least 2 below every
  simpler model's.
- Radiosonde-system change: US sites moved to the RRS / Vaisala RS92 and Lockheed
  Martin Sippican systems mainly between 2005 and 2010. Each station's switch date from
  IGRA2 or NWS metadata enters as a station-level 0/1 dummy before regional averaging.
  Where the date is unknown, a shared 2007 dummy is used and flagged.
- SRH: the same tests on SRH01 differences, reported as secondary (outside the BH
  family), because NARR's stored helicity is 0-3 km and true SRH must be recomputed.

## 8. Decision rules (fixed now)

"NARR artifact supported" for a variable on one side if all three hold:
1. the NARR-minus-observation trend has q <= 0.10 and the sign that would push the
   NARR STP factor in the direction of the sprint 1 dipole on that side (increase in
   the east, decrease in the west);
2. the ERA5-minus-observation trend for the same variable and side has q > 0.10;
3. the BIC-preferred model for the NARR series is not the constant model.

- POSITIVE: supported for at least one variable on each side.
- PARTIAL: supported on one side only.
- NULL: supported nowhere.
- REVERSED (reported, not a pass): an ERA5-minus-observation trend with q <= 0.10 and
  the NARR series flat, which would point at ERA5 instead.

Sensitivity (does not change the decision): the same tests on 1980-2004, before most
radiosonde-system changes; 12 UTC soundings; dropping relocated stations.

## 9. What would change the plan

Nothing in sections 4-8 changes after data is opened. Code bugs found later are fixed
and disclosed, and the analysis is rerun in full; the decision rules stay as written.
