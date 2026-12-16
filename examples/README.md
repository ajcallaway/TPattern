# Examples

- **`quickstart.py`** — no data needed. Plants a known pattern into noise and runs
  the full detect → calibrate → report pipeline.
  ```bash
  python examples/quickstart.py
  ```

- **`reproduce_worldcup.py`** — reproduces the published World Cup results from the
  data shipped in [`../data/`](../data/). Runs out of the box:
  ```bash
  python examples/reproduce_worldcup.py                        # concordance, exclusion, concurrency (~15 s)
  python examples/reproduce_worldcup.py --calibrate            # also the surrogate null at B = 200 (~25 min)
  python examples/reproduce_worldcup.py --calibrate --B 2000   # the paper's B for Section 3.3 and Table 4 (hours)
  ```
  It regenerates: Table 1 (tpattern vs THEME by level, in THEME's exclusion regime and
  with the shipped collapse); the interception exclusion divergence; the
  co-occurrence-vs-sequence analysis and the gap statistics of Section 3.4; and (with
  `--calibrate`) Section 3.3, the goals null comparison, Table 4 (BH, BY and Holm
  survivors) and Table 5. All seeded and deterministic. The paper's Section 3.3 and
  Table 4 counts for the non-goals and defensive-recovery groups were run at
  B = 2,000; the stored run is `results/by_all.json`, written by **`by_all.py`**
  (resumable; hours). The strength-statistic rows of the Table 4 note come from
  `paper/strength_real.py`. The synthetic evidence (Table 2, Table 3, Figure 2) is
  produced by the scripts in [`paper/`](paper/README.md), not by this one.

- **`verify_theme_inputs.py`** — confirms the three shipped CSVs against the input
  files that were given to THEME. Extract `data/theme_inputs/THEME_Edu_v6_inputs.zip`
  first and pass the folder with `--theme-root`.

- **`validate_synthetic.py`** — a quick, approximate synthetic check (one
  configuration, K = 20 per point). Not the paper's generator; see its docstring.

- **`applied_worldcup_analysis.py`** — the by-level counts, dominant patterns,
  concurrency shares and lag-0 / genuine-lag calibrations the applied paper shares
  with the validation paper. The applied paper's per-outcome groups, relabelled
  dataset, pooled contrasts and sensitivity table are not regenerated from this
  repository (its Data Availability statement says so).

  See [`../data/README.md`](../data/README.md) for the data's provenance and how it
  was derived.
