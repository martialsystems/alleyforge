# AlleyForge sprint 1: C2 post-hoc follow-up pre-registration (mean-anchored trend)

Written: Monday 9 November 2026, about 20:15 CST (America/Chicago). Committed before the follow-up was run.
Status: **post-hoc follow-up**. It does not replace the pre-registered C2 result. That result (`preregistration.md`, sha256 f0df18db…3635, outcome NULL) stands as the C2 outcome of sprint 1.

## Why a follow-up

An external audit (Claude Opus, 9 Nov 2026) found a design flaw in C2. The trend forecast used the SciPy Theil-Sen intercept, which anchors the line at median(y). Climatology is anchored at the mean. Smoothed report counts are right-skewed, so under MSE this handicaps the trend forecast by an offset unrelated to the trend.

We know the original C2 outcome and the audit's approximate forecast offsets. This follow-up is therefore not blind, and it is labelled post-hoc.

## Changes from the original C2

Only these:

1. **Trend forecast.** F_trend(t) = mean(y) + b·(t − mean(t)), fitted on 1979–2017 smoothed counts per cell, with b the same Theil-Sen slope as before. The forecast is floored at 0, and an all-zero cell gets F = 0.
2. **No permutation test.** Shuffling forecast/observation year pairing does not test skill against climatology, so none is computed or reported.

Everything else is unchanged:
- Data, gridding and smoothing.
- EF1+ as the primary set.
- 2018–2025 as the primary window.
- F_clim, the 1979–2017 mean.
- SS = 1 − MSE_trend / MSE_clim, computed per half.

## Pass/fail rule (same as the original C2)

- **POSITIVE** if SS_west > 0 **and** SS_east > 0 **and** both 95% lower bounds are > 0. The bounds come from a circular block bootstrap over the 8 out-of-sample years (block 3, 10,000 resamples, seed 20261109).
- Otherwise **NULL**.

Each half is also reported separately: SS, the 95% interval, and whether the half alone has SS > 0 with a lower bound > 0. The per-half results are descriptive, not a gate.

**Stated weakness.** With 8 years, block length 3 and a circular wrap, the bootstrap intervals are weak, close to uninformative. Point estimates carry most of the information. Any half-level statement is exploratory.

## Secondary (descriptive)

- 2018–2024.
- 2018–2025 without 2024.
- All ratings.
- Out-of-sample mean of forecast minus climatology, per half, for comparison with the audit's approximate values (west −0.117, east +0.171).

## Disclosure

This file was written by the same automated analysis process (Grok Bot, "Verify Before Done") that runs the test. Sam approved running the follow-up, not the wording of this rule.
