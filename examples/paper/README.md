# Scripts behind the validation paper's tables and figures

`examples/reproduce_worldcup.py` regenerates every number from the real World Cup
data. These scripts regenerate the synthetic and sensitivity results, which are
heavier and run as several workers writing one JSON each into `results/`.

Run them from the repository root, so that `results/` resolves.

| Script | Produces | Output | Cost |
|---|---|---|---|
| `powercurve_B200.py <w> <of>` | Table 2 panel A, Figure 3 | `results/powercurve_B200_w*.json` | 4 workers, ~20 min |
| `fp_table4gen.py <w> <of>` | Table 2 panel B | `results/fp_t4_w*.json` | 6 workers, ~45 min |
| `fp_strata.py <w> <of> <n>` | Section 3.2, why the per-analysis rate exceeds q | `results/fpstrata_w*.json` | 7 workers, ~45 min |
| `null_regimes_study.py <w> <of> <K>` | Table 4 | `results/nullreg_w*.json` | 8 workers, ~45 min |
| `exclusion_mv2.py` | Table 7 | `results/exclusion_multiverse.json` | single process, ~20 min |
| `recovery_family.py` | Table 2's note (family size m = 1) | `results/recovery_family.json` | single process, ~1 min |
| `verify_matching.py` | Section 3.1, greedy attains the maximum matching | stdout | single process, ~3 min |
| `draw_fig3.py` | Figure 3 image | `results/figs/validation_fig3_powercurve.*` | seconds |
| `render_fig2.py` | the tutorial's Figure 2 image | `results/figs/tutorial_fig2_support_B2000.*` | seconds |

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
