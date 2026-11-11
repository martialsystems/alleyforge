# AlleyForge sprint 1 pre-registration (C2, C1, C4)

Written: 2026-11-09, Monday, about 19:50 CST (America/Chicago), before any C2, C1 or C4 statistic was computed.
Repo: tornado_alley_pinn, server HEAD 70ae4d5 plus its uncommitted diff, local branch `research/sprint1`.
Plan followed: `alleyforge_research_plan.pdf` (25 Oct 2026), Sections 5 and 6, and `era5_term_split_test_plan.md` T5.
Approved by Sam: "Yes, install Git and Python and start the sprint".
The sha256 of this file is recorded in the commit message and in `preregistration.sha256`. Results that do not match these rules are reported as written here and not reframed.

## 0. What was looked at before writing this file

These checks touched no C2, C1 or C4 statistic:

1. Inventory (`scripts/research/sprint1/00_inventory.py`). It found all 39 proxy factor grids for every year 1979–2017 (600 finite cells each), all ERA5 factor grids for 1980–2017 (1979 has 2 finite cells), and the STP products. The 1980–2017 means are: proxy STP 60.5, ERA5 STP 7.18, NARR-true STP 3.18. The factor means are: proxy srh 434.5 against ERA5 srh 63.1, proxy bwd 381 against ERA5 bwd 418, proxy cape 124 against ERA5 cape 94, and proxy lcl 575 against ERA5 lcl 597.
2. SRH sign check (`00_srh_sign_check.py`). `stage_b.layers.srh_layer` returns −160 m² s⁻² for a veering hodograph where the Davies-Jones (MetPy) convention gives +160. The sign is inverted. `stp_factor_fields` floors SRH at 0, so every true-layer product built with `srh01_bunkers` keeps only backing-profile helicity. That covers ERA5-true STP, the ERA5 `srh` factor grids and NARR-true STP.

Consequences, fixed here before any test:
- **NARR-true is not used** in any test. Its scale problem has a code cause (Section 4), and it cannot be fixed without a re-ingest of raw winds, which were deleted. Every NARR quantity below is the **Stage 0 proxy** (NARR hlcy 0–3 km, 10 m–500 hPa shear), and the results say so.
- The **ERA5 STP product** and the **ERA5 `srh` factor** are treated as defective. They appear only in the baseline reproduction (Section 5), and in C4 as a swap flagged INVALID.
- C1 tests only the thermodynamic factors **CAPE and LCL**. The SRH defect does not touch them, and the plan names them as the carriers of the proxy dipole.

## 1. Shared definitions

- Grid: 1° cells, 28–48N, 110–80W (20×30). `grid.axis`. West is lon < −95, east is lon ≥ −95 (`grid.west_east_masks`). Smoothing is the repo Gaussian, σ = 1° (`grid.smooth_gaussian`).
- Trend: Theil-Sen (`scipy.stats.theilslopes`). Per-cell maps and west/east means follow `stage_b.era5.theil_sen_from_cube`.
- Modified Mann-Kendall: Hamed & Rao (1998) variance correction, using lags whose autocorrelation of the Sen-detrended ranks is significant at 5%. Trend-free pre-whitening (Yue et al. 2002) is a sensitivity check only.
- Bootstrap: circular moving-block over years, 10,000 resamples, numpy seed 20261109, percentile 95% intervals.
- FDR: Benjamini–Hochberg at q = 0.10 (Wilks 2016).
- All scripts are deterministic, and each is run twice from a clean output folder. The outputs must match byte for byte (numbers to every printed digit).

## 2. C2: does the 1979–2017 report trend predict 2018–2025?

**Data.** `data/raw/1950-2025_actual_tornadoes.csv` read by `spc.load_spc`. Primary set: EF1+ (`mag >= 1`). Secondary set: all ratings. Annual 1° counts (`grid.annual_counts`), then Gaussian smoothing, exactly the Stage 0 report path. Statements are about the SPC report database, not tornado counts.

**Forecasts per cell, fitted on 1979–2017 smoothed counts only.**
- F_trend(t) = a + b·t, from Theil-Sen slope b and intercept a = median(y) − b·median(t) (the scipy definition), floored at 0. A cell that is all zero gets F = 0.
- F_clim = the 1979–2017 mean.

**Statistic.** For each half H (west, east): MSE_k = mean over cells in H and years 2018–2025 of (F_k − O)², where O is the smoothed observed count. SS_H = 1 − MSE_trend / MSE_clim.

**Uncertainty.** Circular block bootstrap over the 8 out-of-sample years, block length 3, 10,000 resamples. SS is recomputed from the resampled years.

**Permutation null (secondary).** All 8! = 40,320 permutations of the observed years against the forecast years. p = fraction with SS_perm ≥ SS_obs.

**Pass/fail rule (primary, EF1+, 2018–2025).**
- **POSITIVE ("the report dipole trend persisted out of sample")** if SS_west > 0 **and** SS_east > 0 **and** both bootstrap 95% lower bounds are > 0.
- Otherwise **NULL ("no out-of-sample skill over climatology; consistent with relaxation")**.

This is one joint decision (intersection-union), so no multiplicity correction applies to it.

**Secondary and sensitivity analyses (descriptive, not gates).**
- All ratings.
- 2018–2024 only, because whether 2025 is final is unverified.
- 2018–2025 without 2024.
- Tornado days per cell (a day counts once per cell) in place of counts.
- Out-of-sample anomaly sign: mean(O − F_clim) west < 0 < east.
- Kansas control box (37–40N, 102–94.6W): SS for EF1+ and for all ratings.
- Cell map: per-cell exact permutation p for SS > 0, with BH q = 0.10 across the 600 cells. Report the number of cells that pass.

**Baseline check.** Rebuilding the 1979–2017 EF1+ and all-ratings slope maps must reproduce `outputs/stage0/report_slopes_*.npz` to 1e-9.

## 3. C1: a step at 2003 in NARR-proxy minus ERA5?

**Data.** Proxy and ERA5 factor grids `outputs/stage_b/term_split/{proxy,era5}_{cape,lcl}_{year}.npz`, 1980–2017. 1979 is excluded.

**Series.** For factor f ∈ {cape, lcl} and box b ∈ {west, east}: X_src(t) is the mean over the box of the raw (unsmoothed) annual grid. Each source is z-standardised over 1980–2017. D(t) = z_proxy(t) − z_ERA5(t).

**Test statistic.** Δ = mean D(2003–2017) − mean D(1980–2002).
- p-value: residuals e = D minus the epoch means. A circular block bootstrap (block 4, 10,000 resamples) of e gives the null distribution of Δ. Two-sided p = (1 + #{|Δ*| ≥ |Δ|}) / (1 + 10,000).
- CI: block bootstrap (block 4) within each epoch separately, percentile 95%.

**Primary family.** The 4 p-values (cape, lcl × west, east) at the 2003 break, BH at q = 0.10.

**Condition A (a step exists).** At least one of the 4 has BH q ≤ 0.10 **and** raw p < 0.05.

**Condition B (the step accounts for the dipole).** Both of the following must hold:
- B1: the proxy STP product (Stage 0 annual grids, `theil_sen_from_cube`) fails west < 0 < east within **both** 1980–2002 and 2003–2017.
- B2: for every factor whose step passed A, the step-adjusted proxy factor's 1980–2017 east-minus-west mean Theil-Sen slope is at least 50% smaller than the unadjusted one. Step adjustment, per cell:
  - D_cell = z_proxy,cell − z_ERA5,cell.
  - s_cell = mean D_cell(≥2003) − mean D_cell(<2003).
  - proxy_adj(t) = proxy(t) − s_cell · sd_proxy,cell · 1[t ≥ 2003].

**Outcome labels.**
- **POSITIVE** = A and B.
- **PARTIAL** = A but not B, read as "a NARR/ERA5 step exists but does not account for the 95°W pattern".
- **NULL** = not A.

**Secondary (not gates).**
- The same Δ at a 2008 break.
- Placebo breaks: Δ for every break year 1986–2011, reporting the share of placebo |Δ| ≥ |Δ_2003|.
- Pettitt change point and p, and SNHT maximum location, on each D.
- Modified MK (Hamed–Rao) on D over the full period and within each epoch, with a trend-free pre-whitening (TFPW) sensitivity check.
- Proxy STP west/east slopes within each epoch.

## 4. NARR-true scale problem

Resolved as to cause (Section 0, item 2): the SRH sign is inverted in `stage_b.layers.srh_layer`. NARR-true is not used. Section 0 states this before any results. The proposed one-line fix is reported but **not applied** to `src/`, because applying it requires re-ingesting NARR-true and ERA5 winds.

## 5. Baselines that must reproduce before results are trusted

- Proxy STP 1979–2017 (`logs/stage0/freeze/stp_slopes.npz` annual): west −0.15414, east +0.43205 (tolerance 1e-6).
- ERA5 STP against proxy, 1979–2017: climatology spatial r = 0.8005 and slope r = 0.1277 (tolerance 1e-3). This reproduces the logged diagnosis only, on a product now known to be defective.
- Proxy factor term_split 1979–2017: cape −0.2476/+0.4903, lcl −0.4253/+0.1960 (tolerance 1e-6). `logs/stage_b/term_split.json` is only read, never written.

## 6. C4: which ERA5 factor erases the proxy pattern (annual-index T5)

This runs only because all 39 proxy factor years exist.

- P_src = Π_f F_f,src over f ∈ {cape, lcl, srh, bwd}, with each factor normalised to its own source's per-cell 1980–2017 mean.
- **Validation (gate).** P_proxy for 1980–2017 must give west < 0 < east, and its slope map must correlate with the proxy STP slope map at r ≥ 0.6. If either fails, C4 is reported as **UNAVAILABLE** and no swap numbers are interpreted.
- **Swaps.** P_swap(f) = P_proxy × F̃_f,ERA5 / F̃_f,proxy, where the tilde marks a mean-normalised factor.
- **Rule.** Factor f "erases" the pattern if P_swap(f) fails west < 0 < east **and** its east-minus-west slope is at least 50% smaller than P_proxy's. The swap of the `srh` factor is computed but labelled **INVALID (SRH sign defect)**.
- **Uncertainty.** Block bootstrap (block 4, 2,000 resamples) of residuals around the Theil-Sen fit of each west and east box-mean series. Descriptive only, with no multiplicity gate.

## 7. Claims language

C2 results are statements about the SPC report database. There are no greenhouse-attribution claims. Stage B stays incomplete and Stage C stays closed.
