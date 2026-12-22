# Sprint 2 results: radiosonde (IGRA) test of the 95°W dipole, NARR half

Copyright (c) 2026 Martial Systems LLC. Released under the MIT + NO CLAUDE License (MITNC-1.0).

Run 10 November 2026 (CST) on a Windows workstation. Pre-registration
`igra_preregistration.md` (sha256 `e0fead6d…2194`, commit 1eada53), unchanged.
Deviations and interpretations: `deviations_2026-11-10.md` (committed in 5a676da at
04:03 CST, before any test statistic). Numbers: `results.json`. Report:
`sprint2_igra_report.pdf`.

## Outcome by the frozen rules: NULL (decided without ERA5)

The ERA5 download was blocked at first (no CDS credentials on the workstation). It started at
14:54 CST on 10 November and was stopped by the author the same evening after 1980-1982
(deviation 24), so the ERA5 half of the family was not run. The outcome is still settled: every variable-and-side fails a rule
that uses NARR only, and no ERA5 result can make it pass.

| Variable, side | NARR − obs trend (per year) [95% CI] | Hamed–Rao p | Sign pushes toward dipole? | BIC-preferred model | Supported? |
|---|---|---|---|---|---|
| CAPE west | −2.75 J/kg [−4.36, −1.23] | 0.013 | yes | constant (+ moves) | no: rule 3 |
| CAPE east | −0.09 J/kg [−1.49, +1.42] | 0.93 | no | constant | no: rules 1, 3 |
| LCL west | −0.97 m [−2.53, +0.55] | 0.35 | no | constant (+ moves) | no: rules 1, 3 |
| LCL east | +3.17 m [+1.48, +4.49] | 0.003 | no (opposite) | step + trend | no: rule 1 (sign) |

Rule 1 needs a BH q of at most 0.10 over all 8 primary tests; with ERA5 missing, q
cannot be computed, but a NARR p above 0.10 or the wrong sign fails rule 1 whatever q is.

## Points that need care

- **CAPE west is the closest call and depends on how station moves are modelled.** NARR
  CAPE falls relative to the soundings by about 2.8 J/kg per year (Pettitt break 1997,
  p = 0.0001), the direction that would create the western half of the dipole. Four of
  the 13 western stations moved in 1994-1997. With the moves entered as known breaks (as
  section 4 asks and as fixed in the deviations file before results), BIC prefers the
  constant model and rule 3 fails. Post hoc, without the moves covariate, BIC prefers a
  linear trend by 14.5, and CAPE west would then hinge on ERA5 and the BH q. The trend
  also holds in the 9 western stations that never moved (p = 0.006), which argues
  against the moves being the whole story. This is reported, not used to change the
  outcome.
- **LCL east is significant but in the opposite direction.** NARR's LCL rises relative to
  the soundings (break near 1994), which lowers NARR's LCL factor in the east, against
  the dipole. Its timing matches a 1993 change in US radiosonde humidity reporting
  (dewpoint depression capped at 30 °C when RH < 20% before; RH reported instead of
  dewpoint depression in older records), so it may come from the observations, not
  NARR.
- No 2003-centred step: the 2003 step tests give p = 0.11 (CAPE west), 0.48 (CAPE east),
  0.06 (LCL west) and 0.37 (LCL east). Sprint 1's NARR-versus-ERA5 step at 2003 is not
  seen as a NARR-versus-sounding step here.
- 1991 and 1992 are missing in every regional series (US IGRA records have almost no
  soundings in those years).
- Sensitivity, 1980-2004: CAPE west p = 0.13 (slope −2.76), LCL east p = 0.0002. Without
  relocated stations: CAPE west p = 0.006 (9 stations), LCL west p = 0.12.

## Secondary: SRH 0-1 km, NARR − obs (added 10 November 2026, about 15:30 CST)

Run after the NARR pressure-level download finished. Two runs with identical inputs gave
byte-identical outputs. 214,434 soundings valid for SRH. Not part of the decision rule.

| Side | Trend (m²/s² per year) [95% CI] | Hamed–Rao p | Pettitt break (p) | 2003 step (p) | BIC-preferred model |
|---|---|---|---|---|---|
| West (13) | −0.12 [−0.20, −0.02] | 0.017 | 1995 (0.056) | −2.7 (0.022) | constant (+ moves) |
| East (7) | −0.43 [−0.61, −0.26] | 7 × 10⁻⁹ | 2007 (0.0007) | −10.1 (0.0001) | constant + RRS dummy |

NARR SRH falls relative to the soundings on both sides. In the east that is against the
dipole sign, and BIC puts it on the radiosonde replacement system (RRS) changeover of the
late 2000s rather than on a trend, so it may come from the observations (finer
GPS wind profiles). In the west the fall has the dipole sign but BIC prefers a constant.

## Not done

- ERA5 half, BH q values, REVERSED check, MUCAPE: not run; the ERA5 download was stopped
  (deviation 24).
- 12 UTC sensitivity: not run (deviation 3).
