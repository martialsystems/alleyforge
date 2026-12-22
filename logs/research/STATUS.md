# Research sprint status

Copyright (c) 2026 Martial Systems LLC. Released under the MIT + NO CLAUDE License (MITNC-1.0).

Updated 10 November 2026, about 23:00 CST. Times are US Central.

## Sprint 1: is the 95°W STP dipole a NARR artifact? (branches `research/sprint1`, `research/sprint1-fixes`)

- Pre-registration: `logs/research/sprint1/preregistration.md`, sha256 `f0df18db…3635`,
  commit 9e020e5 (9 Nov 2026, 19:42), before any test statistic was computed.
- Pre-registered outcomes (unchanged by the fixes):
  - C2, out-of-sample report trend: **NULL**.
  - C1, NARR-proxy minus ERA5 step at 2003: **PARTIAL** (a step exists in CAPE and LCL
    east and in CAPE west, but by the frozen rules it does not account for the dipole).
  - C4, ingredient swap: **UNAVAILABLE** (gate r = 0.498 < 0.6).
- Fixes after an external audit (`research/sprint1-fixes`):
  - SRH sign in `stage_b.layers.srh_layer` fixed and tested against MetPy. The stored
    ERA5-true and NARR-true products were not rebuilt and are invalid; see
    `logs/research/sprint1/srh_invalidated.md`. Any README or log statement that
    "both true-layer products miss 95°W" rests on those products and is withdrawn
    until a rebuild.
  - Hamed–Rao non-positive variance factor now falls back to the uncorrected variance.
  - C2 post-hoc follow-up (mean-anchored trend, separately pre-registered in b9b1132):
    **NULL**. West SS −0.118 [−0.201, +0.001]; east SS +0.207 [+0.111, +0.284].
    The original NULL stands.
  - Post-hoc BIC: CAPE fits a ramp as well as a 2003 step; LCL east needs a step.
  - 1994 proxy LCL anomaly: located in the NARR 2 m temperature/dewpoint input, not
    patched (`logs/research/sprint1/lcl_1994_note.md`).
  - Report: `logs/research/sprint1/sprint1_report_v2.pdf`.

## Sprint 2: radiosonde (IGRA) test of which reanalysis drifted (branch `research/sprint2-igra`)

- Pre-registration: `logs/research/sprint2/igra_preregistration.md`, sha256
  `e0fead6d199e6a2151f8bc2032b030c21c1755f8f0f4e494c453a9b3968e2194`, commit 1eada53
  (9 Nov 2026), before any data was downloaded. OpenTimestamps proof requested.
- Run 10 Nov 2026 (NARR half): **NULL** by the frozen rules, settled without ERA5.
  13 west / 7 east stations. CAPE west: NARR − obs −2.75 J/kg per year (p = 0.013, dipole
  sign) but BIC prefers constant once station moves enter; LCL east +3.17 m per year
  (p = 0.003) against the dipole sign; CAPE east and LCL west flat. See
  `logs/research/sprint2/results.md` and `sprint2_igra_report.pdf`.
- SRH secondary (NARR − obs, not part of the rule): falls on both sides; east −0.43 m²/s²
  per year (p < 10⁻⁸), best fit a step at the radiosonde replacement (RRS) changeover.
- Closed 10 Nov 2026 on the NARR-half NULL. The ERA5 half was stopped by the author after
  1980-1982 had been downloaded (CDS queue about 2.4-4.6 hours per year) and was not run
  (deviations 23-24). Methods paper: `docs/alleyforge_methods_paper.pdf`. Raw and interim
  data were deleted from the workstation; IGRA2, NARR and ERA5 are public and can be downloaded again
  with `scripts/research/sprint2/`. See `logs/research/sprint2/progress_2026-11-10.md`.
