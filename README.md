# Is the 95°W tornado-environment dipole a reanalysis artifact?

**Pre-registered tests with SPC reports, ERA5 and IGRA2 radiosondes, 1979–2025**

Samuel Wagner · Martial Systems LLC

[Methods paper (PDF)](docs/alleyforge_methods_paper.pdf) · [Scoping review (PDF)](docs/literature-path.pdf) · [Results](logs/research/sprint2/results.md) · [Status](logs/research/STATUS.md) · [Project page](https://martialsys.net/alleyforge)

---

## Abstract

Gensini and Brooks (2018) reported that, over 1979–2017, accumulated significant tornado parameter (STP) from the North American Regional Reanalysis (NARR) decreased west of 95°W and increased east of it. We test whether this east–west dipole reflects the atmosphere or inhomogeneities in NARR. We first reproduce the dipole with a documented NARR proxy (mean Theil–Sen slope −0.154 west, +0.432 east, per year). We then apply three independent, pre-registered tests with decision rules fixed and hash-committed before any test statistic was computed.

1. **Report persistence.** The 1979–2017 report-trend map has no out-of-sample skill over climatology for 2018–2025.
2. **Reanalysis step.** NARR and ERA5 differ by a large step or ramp near the 2003 NARR data-stream change. By the pre-registered criteria, this difference does not account for the dipole.
3. **Radiosonde reference.** 258,686 matched 00 UTC soundings at 20 stations show no NARR-minus-observation drift with the dipole's sign that survives the pre-registered model selection.

The result is a careful negative: we find no evidence that the dipole is a NARR artifact, and no evidence that the report trend persisted. In the course of the work we identified and corrected a sign error in a storm-relative helicity routine, which invalidates earlier true-layer STP products.

## Status

| Test | Question | Pre-registered outcome |
|---|---|---|
| C2 | Does the 1979–2017 report trend predict 2018–2025? | **NULL** |
| C1 | Is the dipole a NARR–ERA5 step at the 2003 R-CDAS switch? | **PARTIAL**: a step exists but does not account for the dipole |
| C4 | Which ERA5 ingredient removes the dipole? | **UNAVAILABLE**: validation gate failed (r = 0.498 < 0.6) |
| IGRA | Does NARR drift against radiosondes with the dipole's sign? | **NULL**, decided by the NARR half |

The study is closed. The ERA5 half of the radiosonde test (ERA5-minus-observation trends, Benjamini–Hochberg q values) was stopped after three years of data had been downloaded and was not run. By construction it cannot change the NULL outcome. Every deviation from the pre-registered plans is listed in the [deviations log](logs/research/sprint2/deviations_2026-11-10.md).

## Key figure

![Regional NARR minus radiosonde anomalies for SBCAPE and LCL height, west and east of 95°W, 1980–2017](docs/alleyforge_methods_paper_files/fig_sprint2_primary.png)

*Regional mean anomalies of NARR minus collocated 00 UTC radiosonde values, 1980–2017. Rows: surface-based CAPE and LCL height. Columns: 13 stations west and 7 east of 95°W. Black lines are Theil–Sen fits; the dotted line marks January 2003. 1991–1992 are absent from the US IGRA2 record.*

## Main findings

**Radiosonde test (NARR minus observations, 00 UTC, 1980–2017)**

| Variable, region | Theil–Sen trend per year [95% CI] | Hamed–Rao p | Change point (Pettitt p) | BIC-preferred model | Supports artifact? |
|---|---|---|---|---|---|
| SBCAPE, west (n = 13) | −2.75 J kg⁻¹ [−4.36, −1.23] | 0.013 | 1997 (0.0001) | constant (+ relocations) | No: dipole sign, but no trend after station relocations |
| SBCAPE, east (n = 7) | −0.09 J kg⁻¹ [−1.49, +1.42] | 0.93 | — | constant | No |
| LCL height, west | −0.97 m [−2.53, +0.55] | 0.35 | — | constant (+ relocations) | No |
| LCL height, east | +3.17 m [+1.48, +4.49] | 0.003 | 1994 (0.004) | step + trend | No: opposite sign |
| SRH 0–1 km, west (secondary) | −0.12 m² s⁻² [−0.20, −0.02] | 0.017 | 1995 (0.056) | constant (+ relocations) | — |
| SRH 0–1 km, east (secondary) | −0.43 m² s⁻² [−0.61, −0.26] | 7 × 10⁻⁹ | 2007 (0.0007) | constant + radiosonde-system dummy | — |

**Report persistence (C2; EF1+, scored 2018–2025).** The MSE skill score against climatology is −0.218 [−0.335, −0.038] west and +0.077 [−0.001, +0.134] east. The rule required both lower bounds above zero, so the outcome is NULL. A post-hoc, separately pre-registered mean-anchored forecast gives −0.118 [−0.201, +0.001] west and +0.207 [+0.111, +0.284] east, also NULL. Reports west of 95°W returned to their 1979–2017 mean; reports east of it exceeded the extrapolated trend.

**Reanalysis step (C1; standardised NARR-proxy minus ERA5 factor sums).** The step at 2003 is +1.48 SD for CAPE east and +1.61 SD for LCL east (BH q = 0.0004 for both), and −0.56 SD for CAPE west (q = 0.046). However, the proxy dipole is absent before 2003 and present after it. Removing the step eliminates 112% of the CAPE contrast but only 49.9% of the LCL contrast, against a pre-registered threshold of 50%. Post hoc, BIC fits CAPE as well with a ramp as with a 2003 step, while LCL east requires a step.

## Methods overview

- **Parameters.** CAPE, LCL height and 0–1 km SRH (Bunkers right-mover motion, Davies-Jones sign) are computed with MetPy 1.7.1, using identical code for soundings and reanalyses. STP factors follow Thompson et al. (2003).
- **Trend and change.** Mann–Kendall with the Hamed–Rao autocorrelation correction (trend-free pre-whitening as a check), Theil–Sen slopes, the Pettitt and SNHT change-point tests, and a circular moving-block bootstrap for steps (10,000 resamples, fixed seed).
- **Model selection.** BIC across constant, step, trend and step-plus-trend models, with radiosonde-system and station-relocation covariates. A model must be at least 2 BIC units better than every simpler model to be preferred.
- **Multiplicity.** Benjamini–Hochberg false discovery rate at 0.10 within each pre-registered family.
- **Out-of-sample skill.** MSE skill score of per-cell Theil–Sen forecasts against climatology, with block-bootstrap intervals.
- **Pre-registration.** Each plan was committed to git before analysis, its SHA-256 recorded, and an OpenTimestamps proof requested. Decision rules are applied as written; post-hoc analyses are labelled and cannot change an outcome.

The full methods, including the corrected helicity sign convention, are in the [methods paper](docs/alleyforge_methods_paper.pdf), Section 3.

## Limitations

- **Observing-system changes.** The radiosonde reference itself changed: humidity reporting in 1993 and the radiosonde replacement system (RRS) in 2005–2010. The LCL-east break (1994) and the SRH-east break (2007) coincide with these. A station-specific RRS date was available for only 1 of 20 stations (Denver).
- **Station relocations.** The SBCAPE-west decision depends on modelling relocations at four western stations in 1994–1997. Without relocation covariates, BIC prefers a trend (by 14.5). Excluding relocated stations, the trend persists (p = 0.006, 9 stations).
- **Sample size.** Only 7 eastern stations qualified (the pre-registered target was 10; the floor was 6). There are 36 usable years and 8 out-of-sample years, including the record year 2024.
- **Proxy definitions.** The NARR proxy uses 0–3 km helicity and 10 m–500 hPa shear, so comparisons with ERA5 use standardised anomalies.
- **Incomplete components.** The ERA5 half of the radiosonde test, the 12 UTC sensitivity, and a rebuild of the true-layer STP products with corrected helicity were not carried out. A 1994 anomaly in NARR 2 m temperature and dewpoint is documented but unresolved.
- **Pre-registration independence.** The plans were written by the same analysis process that executed them, with review by the author.

## Reproducibility

All analysis scripts are deterministic (fixed bootstrap seeds). Repeated runs from clean output folders produced byte-identical result files; see the methods paper, Section 7. Raw observations and reanalysis fields are not stored in the repository. The small frozen inputs needed for the report and reanalysis tests are included (see *Data availability*).

```bash
git clone https://github.com/martialsystems/alleyforge.git && cd alleyforge
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt metpy cdsapi

# Put the frozen inputs where the scripts expect them
mkdir -p outputs/stage_b
cp -r logs/stage0/freeze outputs/stage0
cp -r data/frozen/stage_b/* outputs/stage_b/

# Report and reanalysis tests (C2, C1, C4) and baselines; SPC reports are downloaded (about 9 MB)
python scripts/fetch_spc.py
PYTHONPATH=src python scripts/research/sprint1/run_all.py results_check/sprint1
# compare results_check/sprint1/*.json with logs/research/sprint1/*.json
# (values match; a few BIC and bootstrap p values in c1_results.json can differ in the last floating-point digits across platforms)

# Radiosonde test: downloads IGRA2 (about 2.7 GB) and NARR from NOAA PSL, then parameters and tests
python scripts/research/sprint2/01_igra.py
python scripts/research/sprint2/02_narr.py mono && python scripts/research/sprint2/02_narr.py pres
python scripts/research/sprint2/03_params.py
python scripts/research/sprint2/04_tests.py data/interim/sprint2/params results_check/sprint2_results.json
# optional ERA5 half (needs a Copernicus CDS key in ~/.cdsapirc)
python scripts/research/sprint2/05_era5.py --kind single
```

Unit tests, including the helicity sign tests: `PYTHONPATH=src python -m pytest tests -q`. Tests that need the frozen cubes run once the copy step above has been done; otherwise they are skipped.

The Stage 0 fields (NARR proxy STP and SPC report-trend maps, 1979–2017) are provided as a frozen packet in `logs/stage0/freeze/`, listed with SHA-256 hashes in `logs/stage0/STAGE0_FREEZE.json`. The library code that produced them is in `src/convective_evt/` (`stage0.py`, `stage0_stp.py`, `narr_stp.py`); the original command-line runner depended on an internal workflow package and is not included. The `07_lcl_1994.py` step also scans download logs that are not part of this repository, so its `logs` field will be empty.

## Data availability

The repository contains derived products only: result tables and JSON, figures, the frozen Stage 0 packet (`logs/stage0/freeze/`: annual NARR proxy STP grids and SPC report-trend fields), and frozen annual ERA5 and NARR-proxy STP factor grids for 1979–2017 (`data/frozen/stage_b/`), which are the inputs to the reanalysis-step tests. The ERA5 STP grids in `data/frozen/stage_b/era5_stp_annual/` were built with the helicity routine before its sign correction and are used only for the baseline correlation check. Raw inputs are public and are retrieved by the scripts above.

| Dataset | Source | Licence / terms |
|---|---|---|
| SPC tornado reports, 1950–2025 | NOAA Storm Prediction Center, [spc.noaa.gov/wcm](https://www.spc.noaa.gov/wcm/) | US Government work, public domain |
| NARR (Mesinger et al. 2006) | NOAA PSL, [psl.noaa.gov/data/gridded/data.narr.html](https://psl.noaa.gov/data/gridded/data.narr.html) | NOAA PSL open data, no restrictions; acknowledgement requested |
| ERA5 single and pressure levels (Hersbach et al. 2020) | Copernicus Climate Change Service, CDS, doi:[10.24381/cds.adbb2d47](https://doi.org/10.24381/cds.adbb2d47), doi:[10.24381/cds.bd0915c6](https://doi.org/10.24381/cds.bd0915c6) | CC BY 4.0 |
| IGRA version 2 (Durre et al. 2018) | NOAA NCEI, doi:[10.7289/V5X63K0Q](https://doi.org/10.7289/V5X63K0Q) | US Government work, public domain |

*This work contains modified Copernicus Climate Change Service information (2026). Neither the European Commission nor ECMWF is responsible for any use that may be made of the Copernicus information or data it contains.*

## Repository layout

```
data/frozen/stage_b/      frozen ERA5 and NARR-proxy STP factor grids (inputs to C1, C4 and baselines)
docs/                     methods paper (PDF + HTML source + figures), scoping review
logs/research/            pre-registrations (.md, .sha256, .ots), results JSON, reports, status
  sprint1/                report-persistence and reanalysis-step tests (C1, C2, C4)
  sprint2/                radiosonde test: stations, results, deviations log, progress notes
logs/stage0/              frozen Stage 0 packet (proxy STP dipole)
scripts/                  SPC and ERA5 download scripts; research/ holds the pre-registered analyses
src/convective_evt/       library code (reports, STP, reanalysis layers, statistics)
tests/                    unit tests (including SRH sign tests)
```

The analysis was developed in a private repository. Commit hashes cited in the reports and pre-registrations refer to that repository. The pre-registration files are included byte-for-byte, so their SHA-256 hashes (`*.sha256`) and OpenTimestamps proofs (`*.ots`) can be checked here independently; for that reason one of them still carries its original copyright line.

## Supplementary material

- Pre-registrations: [report and reanalysis tests](logs/research/sprint1/preregistration.md) (SHA-256 `f0df18db…3635`, commit 9e020e5); [C2 follow-up](logs/research/sprint1/c2_posthoc_prereg.md) (`17b0e2ea…0972`, b9b1132); [radiosonde test](logs/research/sprint2/igra_preregistration.md) (`e0fead6d…2194`, 1eada53).
- Analysis reports: [report and reanalysis tests, v2](logs/research/sprint1/sprint1_report_v2.pdf); [radiosonde test](logs/research/sprint2/sprint2_igra_report.pdf).
- [Deviations log](logs/research/sprint2/deviations_2026-11-10.md), [helicity-defect invalidation list](logs/research/sprint1/srh_invalidated.md), [1994 LCL note](logs/research/sprint1/lcl_1994_note.md), [progress notes](logs/research/sprint2/progress_2026-11-10.md).

## Citation

```bibtex
@techreport{wagner2026dipole,
  author      = {Wagner, Samuel},
  title       = {Is the 95{\textdegree}{W} Tornado-Environment Dipole a Reanalysis Artifact?
                 {P}re-registered Tests with Reports, {ERA5} and Radiosondes},
  institution = {Martial Systems LLC},
  year        = {2026},
  month       = nov,
  url         = {https://github.com/martialsystems/alleyforge/blob/main/docs/alleyforge_methods_paper.pdf}
}

@software{wagner2026alleyforge,
  author       = {Wagner, Samuel},
  title        = {alleyforge: analysis code and results for the 95{\textdegree}{W} dipole study},
  year         = {2026},
  howpublished = {\url{https://github.com/martialsystems/alleyforge}}
}
```

## References

- Durre, I., Yin, X., Vose, R. S., Applequist, S., & Arnfield, J. (2018). Enhancing the data coverage in the Integrated Global Radiosonde Archive. *J. Atmos. Oceanic Technol.*, 35, 1753–1770. doi:[10.1175/JTECH-D-17-0223.1](https://doi.org/10.1175/JTECH-D-17-0223.1)
- Gensini, V. A., & Brooks, H. E. (2018). Spatial trends in United States tornado frequency. *npj Clim. Atmos. Sci.*, 1. doi:[10.1038/s41612-018-0048-2](https://doi.org/10.1038/s41612-018-0048-2)
- Gensini, V. A., Mote, T. L., & Brooks, H. E. (2014). Severe-thunderstorm reanalysis environments and collocated radiosonde observations. *J. Appl. Meteor. Climatol.*, 53, 742–751. doi:[10.1175/JAMC-D-13-0263.1](https://doi.org/10.1175/JAMC-D-13-0263.1)
- Graber, M., Trapp, R. J., & Wang, Z. (2024). The regionality and seasonality of tornado trends in the United States. *npj Clim. Atmos. Sci.*, 7. doi:[10.1038/s41612-024-00698-y](https://doi.org/10.1038/s41612-024-00698-y)
- Hamed, K. H., & Ramachandra Rao, A. (1998). A modified Mann-Kendall trend test for autocorrelated data. *J. Hydrol.*, 204, 182–196. doi:[10.1016/S0022-1694(97)00125-X](https://doi.org/10.1016/S0022-1694(97)00125-X)
- Hersbach, H., et al. (2020). The ERA5 global reanalysis. *Q. J. R. Meteorol. Soc.*, 146, 1999–2049. doi:[10.1002/qj.3803](https://doi.org/10.1002/qj.3803)
- Mesinger, F., et al. (2006). North American Regional Reanalysis. *Bull. Amer. Meteor. Soc.*, 87, 343–360. doi:[10.1175/BAMS-87-3-343](https://doi.org/10.1175/BAMS-87-3-343)
- Taszarek, M., et al. (2021). Comparison of convective parameters derived from ERA5 and MERRA-2 with rawinsonde data over Europe and North America. *J. Climate*, 34, 3211–3237. doi:[10.1175/JCLI-D-20-0484.1](https://doi.org/10.1175/JCLI-D-20-0484.1)
- Thompson, R. L., Edwards, R., Hart, J. A., Elmore, K. L., & Markowski, P. (2003). Close proximity soundings within supercell environments obtained from the Rapid Update Cycle. *Wea. Forecasting*, 18, 1243–1261. doi:[10.1175/1520-0434(2003)018<1243:CPSWSE>2.0.CO;2](https://doi.org/10.1175/1520-0434(2003)018%3C1243:CPSWSE%3E2.0.CO;2)

The full reference list is in the methods paper.

## Licence

Code and documents are released under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE). Copyright (c) 2026 Martial Systems LLC. Third-party data retain their own terms (see *Data availability*).

## Contact

Samuel Wagner, Martial Systems LLC. Please open an issue on this repository.
