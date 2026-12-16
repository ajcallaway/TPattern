# Scripts behind the validation paper's tables and figures

`examples/reproduce_worldcup.py` regenerates every number from the real World Cup
data. These scripts regenerate the synthetic and sensitivity results, which are
heavier and run as several workers writing one JSON each into `results/`.

Run them from the repository root, so that `results/` resolves.

| Script | Produces | Output | Cost |
|---|---|---|---|
| `powercurve_B200.py <w> <of>` | Table 2 panel A, Figure 2 (K = 100, the seeds of Supplementary Table S1) | `results/powercurve_B200_w*.json` | 4 workers, ~20 min (≈60 CPU-min) |
| `fp_strata.py <w> <of> <n>` | Table 2 panel B (37% of null analyses admit a pattern under per-level BH, 0% pooled, 1% Holm; 5.3 strata, 75.9 composites; 43 of 533 strata, 71 of 7,590 hypotheses) and Section 3.2 | `results/fpstrata_w*.json` | 7 workers, ~45 min (≈2.5 min per dataset per core) |
| `fp_table4gen.py <w> <of>` | the Table 2 note's fixed-seed replication of panel B (25 of 100, Holm 1%) | `results/fp_t4_w*.json` | 6 workers, ~45 min |
| `null_regimes_study.py <w> <of> <K>` | Table 3 (K = 25 per cell) | `results/nullreg_w*.json` | 8 workers, ~20-40 min |
| `summarise_results.py` | pools the shards above into the Table 3 and Table 2 panel B cells with Wilson intervals | `results/nullreg_summary.json`, `results/fpstrata_summary.json` | seconds |
| `../by_all.py` | Table 4 at B = 2,000 for all three groups (BH, BY, Holm survivors and q-values) | `results/by_all.json` | resumable; hours (non-goals is 1,299 sequences) |
| `strength_real.py <group>` | the strength-statistic rows of the Table 4 note and Section 3.4 (same surrogates as the count statistic) | `results/strength_real_<group>_B2000.json` | hours per group, parallel workers |
| `strength_sims.py power\|fp` | Section 3.2's count-versus-strength comparison on the synthetic arms | `results/strength_<mode>_B200.json` | hours |
| `exclusion_mv2.py [group ...]` | Table 6 (all three groups; a group name restricts the run) | `results/exclusion_multiverse.json` or `exclusion_<group>.json` | ~20 min; the non-goals no-exclusion cell alone is ~6 min |
| `recovery_family.py` | Table 2's note (family size m = 1 at every planted fraction) | `results/recovery_family.json` | single process, minutes |
| `verify_matching.py` | Section 3.1 and Supplementary Note S1, greedy attains the maximum matching (200,000 of 200,000 at lag 1; 102 short at lag 0) | stdout | single process, ~15 s to 3 min |
| `calib_real_regime.py <w> <of>` | the real-regime calibration shards cited in Section 3.3 | `results/realregime_*_w*.json` | workers, hours |
| `draw_fig3.py` | Figure 2 image (the power curve; the file keeps its historical name) | `results/figs/validation_fig3_powercurve.*` | seconds |
| `render_fig2.py` | the tutorial's Figure 3 image (prevalence; the file keeps its historical name) from the deposited B = 2,000 non-goals calibration | `results/figs/tutorial_fig2_support_B2000.*` | seconds |

Every script writes under the repository's `results/` (created if absent) and can be
started from any directory. The JSON evidence behind the published tables is committed
in `results/`, so the figure scripts and the summariser run without re-running the
studies; re-deriving everything from scratch is roughly one CPU-hour for the power
curve, four for the strata study, five for the null regimes, and several for the
strength and B = 2,000 runs.

Every script fixes its seeds. `powercurve_B200.py` and `fp_table4gen.py` were
reconstructed after the originals were lost; each was checked against the stored
JSON before being committed (`fp_table4gen.py` reproduces seed 1000 exactly at
det = 67, fdr = 0; `powercurve_B200.py` reproduces the planted counts 9, 30 and
60 at fractions 0.03, 0.10 and 0.20).

Two points worth knowing before reading the outputs.

**The two synthetic arms use different generators and different settings, on
purpose.** The recovery arm (`powercurve_B200.py`) runs the advisor's default
frequent-event rule, which at a background rate of 2.5 excludes all eight
background types and leaves only the planted pair eligible, so the correction
family is m = 1 and the curve is power with no multiplicity cost. The
false-positive arm (`fp_table4gen.py`) passes `exclude_events=[]`, so all ten
types stay eligible and a null dataset yields about 75 composite patterns.

**On data where every hypothesis is null, every survivor is a false discovery.**
The false-discovery proportion is therefore 1 whenever anything survives, and
the quantity Benjamini-Hochberg controls reduces to the probability that an
analysis admits anything at all. `fp_strata.py` measures that probability under
the per-level stratification the package applies, under a pooled correction, and
under Holm, and records the size of the stratum each survivor came from.
