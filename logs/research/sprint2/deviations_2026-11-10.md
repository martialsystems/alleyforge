# Sprint 2 deviations and interpretations, 10 November 2026

Copyright (c) 2026 Martial Systems LLC. Released under the MIT + NO CLAUDE License (MITNC-1.0).

The pre-registration (`igra_preregistration.md`, sha256 `e0fead6d…2194`, commit 1eada53) is
unchanged. Everything below was decided while implementing it, before any
reanalysis-minus-observation series or test statistic was computed, unless marked otherwise.
Each item is either a deviation (the plan says one thing, the run does another) or an
interpretation (the plan is silent or ambiguous and a choice had to be made).

## Deviations

1. **ERA5 not obtained (blocking).** No Copernicus CDS credentials exist on the workstation (no
   `.cdsapirc`, no `CDSAPI_*` environment variables, and the `cdsapi` package is not
   installed). The ERA5 half of the primary family, the ERA5 condition in the decision rule
   (section 8, rule 2), the REVERSED check and the ERA5 SRH secondary could not be run. The
   Benjamini-Hochberg family therefore has 4 of its 8 p-values. The decision is reported as
   far as the NARR half can settle it (see the results); it is not a final verdict.
2. **MUCAPE not computed.** It is only used against ERA5, which is missing.
3. **12 UTC sensitivity not run.** It needs a second set of reanalysis extractions; it
   cannot change the decision (section 8) and was dropped to keep downloads small.
4. **NARR pressure levels 1000-350 hPa** are used for the SRH profile (the plan says
   "mandatory levels plus the surface"). NARR has no observed-level structure; its own
   pressure levels up to 350 hPa are needed so the 0-6 km Bunkers motion reaches 6 km above
   the highest stations (Denver, Albuquerque, 1.6 km).

## Interpretations

5. **Reanalysis CAPE is the stored field** (NARR `cape`, surface-based), as section 3
   lists. Section 5 says all parameters are computed with MetPy; recomputing NARR CAPE would
   need NARR 3D temperature and humidity, which section 3 does not list. Observed CAPE is
   MetPy `surface_based_cape_cin` on the sounding (levels at or below the surface pressure
   up to 100 hPa, no virtual-temperature correction).
6. **LCL** for both soundings and NARR: MetPy `lcl` from the surface (2 m for NARR)
   temperature and dewpoint, then the hypsometric height of the LCL above the surface.
   The observed surface pressure is the pressure input for both, so only T and Td differ.
7. **Dewpoint from RH.** US IGRA records before about 1993 carry relative humidity and no
   dewpoint depression. The surface dewpoint is then MetPy
   `dewpoint_from_relative_humidity`. IGRA metadata also records a 1993 change in how low
   humidity was reported (dewpoint depression set to 30 C when RH < 20% before it); this is
   an observing change in the reference series itself and is noted, not corrected.
8. **Heights.** Thermodynamic-level heights come from hypsometric integration from the
   surface; wind-only levels use their reported geopotential height minus the surface
   height. The "fewer than 6 levels below 3 km" rule is applied to temperature levels for
   CAPE and LCL and to wind levels for SRH.
9. **NARR SRH profile**: the 10 m wind at 10 m, then the pressure levels whose height is
   more than 10 m above the NARR surface height at the grid point.
10. **"Not the constant model" (rule 3)** is read as "not the constant model and not the
    constant-plus-radiosonde-dummy model": a model that only steps at the radiosonde change
    describes a change in the observations, not in the reanalysis.
11. **Station moves as known breaks (section 4).** Each station contributes a 0/1 step at each
    IGRA2 "STATION MOVED" date in 1980-2017; the regional mean of these steps enters every
    BIC model as a fixed covariate on that side. The "dropping relocated stations"
    sensitivity is also run.
12. **Radiosonde-system dates.** IGRA2 station histories for these stations mostly end in the
    late 1990s. A station-specific date is used where the metadata names an RRS, RS92 or
    LMS sonde change in 2004-2012 (only Denver, 2008.75); every other station uses the
    shared 2007 dummy, flagged, as section 7 provides.
13. **Station-year to regional series.** Station anomalies are taken against each station's
    own mean over the years it has data; years with no station data are dropped from the
    regional series and the bootstrap treats the remaining years as consecutive.
14. **Step-test bootstrap** follows sprint 1's method (resample residuals around the two
    epoch means), with the pre-registered block length 5.
15. **Station count.** The rule leaves 13 west and 7 east stations. East is below 10, so it is
    reported and run, as section 4 provides (6 or more is enough to run). Several long
    eastern records (Springfield, Shreveport, Wilmington, Chanhassen, Quad City, Jacksonville)
    qualify in only 22-23 years, from about 1995, when their metadata also show a station
    move. The rule is applied as written; records are not joined across moves or IDs.

## Addendum, 10 November 2026, about 04:50 CST (before any ERA5 data exists)

16. **ERA5 extraction code** (`05_era5.py`, written by Claude Code from a specification):
    the request area is the stations' bounding box padded by 0.5° and rounded outward to the
    0.25° grid; the nearest grid point is used.
17. **MUCAPE** (for the ERA5 comparison only): MetPy `most_unstable_cape_cin`, searching only
    levels with a real dewpoint (from dewpoint depression, otherwise RH) in the lowest
    300 hPa; fewer than 2 such levels gives NaN.
18. **ERA5 SRH profile**: 10 m wind at 10 m, with its pressure from ERA5 surface pressure and
    2 m temperature (hypsometric), plus pressure levels more than 10 m above the grid surface
    and below the surface pressure.
19. **NARR SRH secondary** is computed only once the NARR pressure-level download is complete.
    The primary results were produced with that step switched off (`S2_SKIP_NARR_SRH=1`) so
    that every rerun saw identical inputs.

## Addendum, 10 November 2026, about 15:30 CST (before any ERA5 statistic exists)

20. **ERA5 pressure-level requests are monthly.** The CDS rejected a yearly pressure-level
    request ("cost limits exceeded"). Claude Code changed `05_era5.py` to request pressure
    levels one month at a time and join the months into the same yearly outputs, and added
    `--kind single|pres|all`. Single-level requests are unchanged.
21. **ERA5 requests run one at a time per dataset.** Parallel requests were rejected by the
    CDS ("Maximum number queued requests for this dataset has been reached"), so one
    single-level and one pressure-level process run in sequence over 1980-2017.
22. **NARR SRH secondary** was computed with the NARR pressure-level download complete, ERA5
    switched off (`S2_SKIP_ERA5=1`). The primary NARR numbers are unchanged by it.

## Addendum, 10 November 2026, about 19:55 CST (before any ERA5 statistic exists)

23. **ERA5 pressure levels and ERA5 SRH dropped.** The first of 456 monthly pressure-level
    requests was still unstarted in the CDS queue after about 5 hours (submitted 15:03 CST),
    and the queue was taking about 4.6 hours per single-level year. ERA5 SRH is a secondary
    measure and no ERA5 result can change the NULL outcome, which the NARR half settles.
    With the author's approval the pressure-level download was stopped at 19:53 CST and its queued
    CDS request deleted. ERA5 single levels (2 m T, 2 m Td, CAPE, 10 m wind, surface
    pressure) continue, for the ERA5 half of the primary family (rule 2, BH q, REVERSED
    check, MUCAPE). ERA5 SRH will be reported as not run.

## Addendum, 10 November 2026, about 23:00 CST

24. **ERA5 surface half stopped; the sprint closes on the NARR-half NULL.** On 10 November
    2026 the author chose to stop the ERA5 single-level download. ERA5 for 1980, 1981 and 1982 had
    been extracted (the CDS queue took about 2.4-4.6 hours per year); the open CDS request
    was deleted and the extracted station-point arrays were not used. The ERA5 half of the
    primary family, the BH q values, rule 2, the REVERSED check and MUCAPE were not run.
    The outcome stays NULL, which the NARR half settles by rules 1 and 3 alone.
