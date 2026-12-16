# Changelog

## 0.1.19 — 2026-12-16

The worked-example notebook pins the version it installs. **No analysis code changed**:
the only difference under `tpattern/` is the version string itself, so every number
produced under 0.1.15 through 0.1.18 is reproduced exactly.

- **`colab/tpattern_worked_example.ipynb` pins its own dependencies.** Step 0 previously
  ran `git clone` on the default branch and `pip install tpattern` unpinned, so a reader
  opening the notebook got whatever was current rather than the release the tutorial paper
  describes. It now clones `--branch v0.1.19` and installs `tpattern==0.1.19`, which is
  what the paper's claim that the example "reproduces as printed" requires.
- **`r/DESCRIPTION`** is brought up from 0.1.16 to match, ahead of the CRAN resubmission.

## 0.1.18 — 2026-11-15

A second surrogate statistic, as an option. **Default unchanged; no number produced
with the default changes**: with `statistic="count"` (the default) `calibrate()` draws
the same surrogates in the same order and returns the same `p_emp`, `fdr_q`,
`fdr_q_by`, `fwer_keep`, `p_emp_strength` and surrogate counts as 0.1.17 (pinned by
`tests/test_statistic_option.py`, and the goals genuine-lag B = 2000 headline
re-verified: 12 detected, BH 1, BY 1, Holm 0, p = .0004998, q_BH = .005997,
q_BY = .01861).

- **`calibrate(statistic="count" | "strength")`.** `"strength"` is the
  signature-matched strength statistic: each surrogate is still run through the full
  detector, so the critical-interval search is repeated in every surrogate, but a
  surrogate beats a real pattern when its own same-signature pattern reaches at least
  the real pattern's analytic strength, -log10(critical-interval p), rather than its
  occurrence count. Absent signatures score 0; p = (1 + beats)/(B + 1); BH, BY and
  Holm per level as before. It is intended as a pre-specified sensitivity analysis
  beside the count, not a replacement for it. An unknown statistic raises
  `ValueError`.
- **Both statistics are computed in every run, on identical surrogates.** Each
  `Calibrated` now also carries `p_emp_count`, `fdr_q_count`, `fdr_q_by_count`,
  `fwer_keep_count` and `p_emp_sigstrength`, `fdr_q_sigstrength`,
  `fdr_q_by_sigstrength`, `fwer_keep_sigstrength`; `statistic` only chooses which
  set fills `p_emp`/`fdr_q`/`fdr_q_by`/`fwer_keep`. `CalibrationResult.statistic`
  records the choice and `kept(method, statistic=None)` can read either.
  `compare_nulls()` passes `statistic` through.
- **No fixed-interval re-count.** Re-scoring each surrogate at the interval found on
  the real data was considered and rejected: it conditions on an interval chosen on
  the observed data, and in preliminary null analyses (B = 200) it admitted a pattern
  in 20 of 20. The `calibrate()` docstring states the null each offered statistic
  tests and why this one is absent.
- **`methods_text()`** adds one clause describing the strength statistic when (and
  only when) a result calibrated with `statistic="strength"` is passed; the default
  paragraph is unchanged.

## 0.1.17 — 2026-11-14

Reporting-layer completion and two silent-failure fixes. **No change to any
detection or calibration number**: `ci.py`, `detect.py` and `significance.py` are
untouched, so every result produced with 0.1.16 reproduces identically.

- **`fdr_q_by` is now an output column.** The Benjamini-Yekutieli q-value was
  already computed in `significance.py` and carried on every `Calibrated` object,
  but `patterns_table()` never emitted it, so the dependence-robust decision the
  documentation tells users to report was not actually reachable from the results
  table. It is now written alongside `fdr_q`, and the console summary prints it.
- **`methods_text()` names the Benjamini-Yekutieli correction.** The generated
  Methods paragraph described only Benjamini-Hochberg and Holm. It now states the
  dependence-robust correction and, because the corrections are stratified by
  level, warns that q-values are comparable within a level but not across levels.
- **`interpret()` no longer labels a pattern "Robust" on Benjamini-Hochberg
  alone.** Where BH clears the threshold but Benjamini-Yekutieli does not, the
  plain-English verdict now says so explicitly, because BH's claim rests on an
  independence assumption that overlapping patterns violate. The "Borderline"
  band, `(q_target, 2*q_target]`, is documented as the reporting convention it is.
- **`randomise_sample()` raises on an unknown null name.** It previously fell
  through to shuffling for any name other than `"rotation"`, so
  `randomise_sample(obs, "profile", rng)` silently returned shuffle surrogates
  and answered a different question than the caller asked. `calibrate()` branches
  on `null="profile"` before reaching this function, so no released result was
  affected, but the function is reachable directly. It now accepts only
  `rotation`, `shuffle` and `shuffling`, and points at `profile_surrogate` for the
  profile-preserving null.
- **`support_profile(mark_thresholds=True)` no longer crashes.** A bool reads
  naturally as "draw the usual threshold lines" but raised an opaque
  `TypeError: 'bool' object is not iterable` from inside the drawing code. `True`
  now means the default `(0.10, 0.25)` and `False` means none.
- **`advisor.recommend()`'s uniformity floor raised from 15 to 20 occurrences**, matching
  `diagnostics.within_type_diagnostics`, which already defaulted to 20, and matching what the
  papers describe. On the World Cup data both floors test the same 9 of 19 event types, so no
  reported number changes; the defaults simply now agree with each other and with the text.
- **`calibrate()`'s docstring no longer says "FDR is fine at B=200".** At B = 200 the goals
  genuine-lag analysis returns no survivor, because the floor of 1/201 and the level-1 family of
  12 put the headline motif at q = .0597. The docstring now gives the worst-case rule, B > m/q.
- **`examples/reproduce_worldcup.py`** had a printed expectation line still quoting
  the 0.1.4 survivor counts (`non-goals 54/103, defensive recovery 20/45`) beside
  the freshly computed ones (`53/103`, `21/45`). Refreshed to the 0.1.16 values.

## 0.1.16 — 2026-11-07

The THEME comparison inputs, archived.

- **`data/theme_inputs/`** adds the THEME Edu v6 observation files used for the
  fidelity comparison (`THEME_Edu_v6_inputs.zip`, 2,144 files), the settings THEME
  was run under (`vvt_reference.vvt`) and a README describing both. They are the
  same derived World Cup sequences already in `data/`, in THEME's per-sequence
  layout; `examples/verify_theme_inputs.py` confirms the two agree exactly across
  all 2,138 sequences. Depositing them here means a THEME licence holder can repeat
  the comparison independently.
- **Python 3.9 support dropped** (`requires-python = ">=3.10"`). 3.9 reached end of
  life in October 2025 and `ubuntu-latest` no longer provides it, so it was no
  longer being tested; the matrix is now 3.10, 3.11 and 3.12, and `checkout` and
  `setup-python` are bumped to v7.
- **No analysis-code changes.** Results produced with 0.1.15 reproduce identically.

## 0.1.15 — 2026-11-07

Dependence-robust false-discovery control.

- **Benjamini-Yekutieli FDR** added alongside Benjamini-Hochberg. Surrogate p-values
  for patterns that share events are dependent, where BH assumes independence or
  positive dependence (PRDS); BY (BH scaled by the harmonic factor c(m) = sum 1/i)
  controls the false-discovery rate under arbitrary dependence. Every calibrated
  pattern now carries `fdr_q_by` alongside `fdr_q`, and `result.kept("fdr_by")`
  returns the dependence-robust survivor set. BH remains the default; BY is the
  conservative companion to report under dependence.
- **`validate_synthetic.py`** now reports the false-positive rate **per analysis**
  (the fraction of independent null datasets with at least one survivor, bounded
  3/D by the rule of three over D independent datasets) rather than a per-pattern
  count over dependent within-dataset patterns.

## 0.1.14 — 2026-08-10

An R interface, and a README that leads with the method.

- **R package (`r/`).** A thin, idiomatic R interface via `reticulate`, so R users
  (common in psychology and behavioural science) can run the exact same engine —
  no reimplementation, no drift. `install_tpattern()` sets up Python for them once;
  `tpattern_analysis()` runs the whole flow in one call; `read_events()` / `advise()`
  / `calibrate_patterns()` / `results_table()` / `tpattern_report()` map the pipeline
  step by step; `advise()` pulls the data-driven advisor through in full (printed
  interpretation, a structured table, and a Methods paragraph); `new_analysis()`
  writes a heavily-commented starter `my_analysis.R`. Installable now with
  `remotes::install_github("ajcallaway/TPattern", subdir = "r")`, CRAN-ready.
- **README** reframed around the published algorithm it implements (critical-interval
  binomial test on the NX/T baseline; Magnusson, 2000) rather than a comparison to
  THEME, with SOF-CODER (Jonsson et al., 2006) and `read_sofcoder` interop noted; the
  Colab notebooks are featured up top; the DOI badge now renders reliably; and a
  "Using tpattern from R" section points R users at the interface.

## 0.1.13 — 2026-08-05

Getting started, and templates to adapt.

- **`new_analysis()` writes a copy-and-adapt starter script** so a learner can go from the
  tutorial to their own data: load, inspect, `recommend()`, configure, calibrate, report, with
  every line to change marked `# <-- EDIT` and a pointer to `explain()` for each setting. Three
  variants (`new_analysis(template=...)`): **`basic`** (one group), **`two_groups`** (compare two
  groups with odds ratios and a forest plot), and **`null_choice`** (core vs shell — which null a
  pattern survives). All three also ship under `examples/` and are exported as `new_analysis`.
- **README rewritten around the user.** A one-minute *Getting started* (install →
  `new_analysis()` → edit → run) and a *What you get* summary of the recent developments:
  forgiving data import, the chance model, temporal reporting, readable output, the single
  reference behind `explain()`/`PARAMETERS.md`, and the shared figure style.

## 0.1.12 — 2026-08-04

Readable names, and one reference for every setting and output.

- **`tpattern/reference.py` is a single registry** for every setting and output column,
  each with what it does, its range, the recommended value, and what higher/lower means.
  Everything is generated from it: `explain("min_lag")` / `explain_settings()` /
  `explain_columns()` in code, the new **`PARAMETERS.md`**, the tutorial's settings and
  output-column tables, and the plain-language field labels in the Colab form — so the
  code, the paper and the notebook cannot drift (the same pattern as `CHECKS`).
- **The two opaque output columns are renamed** for readability: `p_emp` →
  **`monte_carlo_p`** and `fwer_keep` → **`survives_fwer_holm`** (`fdr_q` and the rest were
  already legible). The internal `Calibrated` attributes are unchanged; `patterns_table`'s
  `sort=` still accepts the old names.
- **The Colab settings form now describes each field** in plain English, so the
  checkboxes and numbers are no longer bare variable names.
- `explain`, `explain_settings`, `explain_columns`, `parameters_markdown`, `SETTINGS`
  and `COLUMNS` are exported.


## 0.1.11 — 2026-08-03

Report the temporal content, and a fuller default output set.

- **Observed timing is now reported for every pattern.** Each pattern occurrence has a
  start, end and duration (`end - start`); for a two-event pattern that is the lag from
  the first event to the second. `patterns_table` now carries `duration_median_ms`,
  `duration_iqr_ms` and `duration_range_ms`, the plain-English verdict states the median
  lag in words, and the dendrogram annotates each join with its **median** timing (with
  the critical interval shown smaller beneath). This is the temporal information the
  method computes but T-pattern reporting usually leaves buried — THEME exposes it only
  as an on-demand "Pattern Duration" export; here it is summarised and on by default, for
  significant and non-significant patterns alike, so a reader can weigh practical
  relevance themselves. No practical-importance threshold (MCID/MDC) is claimed; the
  descriptive timing and the statistical test are reported separately.
- **Units are labelled** everywhere (ms), fixing an interval printed without a unit.
- **New default tables**, reproducing the useful THEME "Generate Tables" exports but
  emitted by default: `pattern_durations()` (one row per occurrence), `event_type_roles()`
  (how often each type is first / inner / last in patterns), `connections()` (what follows
  what), and `data_summary()` (per-type counts, prevalence and rate before detection).
- **New figures**: `duration_plot()` (a pattern's temporal signature — the spread of its
  occurrence durations) and `occurrence_plot()` (when each event type occurs within its
  observation). Opt-in `interval_counts()` supports before/after-split phase analysis.
- **`report()` emits all of the above by default** (pass `observations=` for the data
  summary and occurrence plot).
- **Figures share a customisable style** (`tpattern.viz.STYLE`): colours, fonts, grid and
  resolution live in one dict a user can edit to restyle every plot without touching the
  plotting code.

## 0.1.10 — 2026-08-03

Read your own, un-cleaned data with plain-language feedback.

- **`read_table` now checks the data and explains what it finds.** Instead of silently
  dropping unusable rows, it runs a set of checks and reports, in plain language, what was
  found, how much of the file was affected (as a percentage), and how to fix it. Each check
  has a stable code: `E` codes stop the read (something must be fixed first) and raise the new
  **`DataFormatError`**; `W` codes are warnings (the data loads, but rows were left out or a
  label is ambiguous); `I` codes are information (nothing lost — e.g. the effective sample, a
  dominant event type, a high same-timestamp fraction). By default the report prints only when
  there is a warning or error to act on; pass `report="all"` to see the information notes too,
  or `report=False` to silence it. The clean-data path is unchanged, so existing analyses read
  byte-identically. A UTF-8 byte-order mark (Excel) is stripped automatically.
- **`DataFormatError`, `check_reference()` and `CHECKS`** are exported. `CHECKS` is the single
  registry the runtime messages and the tutorial's Appendix A are both generated from, so the
  paper and the software cannot drift apart.
- **`methods_text()` now reports the effective sample** — how many observations contained at
  least two events (and could host a pattern) alongside the number submitted — so a Methods
  statement cannot overstate what was analysed.

## 0.1.9 — 2026-07-28

`read_table` reads the schema it documents, with no arguments.

- **`end`, `obs_start`, `obs_end` now default to their conventional column names** (`"end"`,
  `"obs_start"`, `"obs_end"`) instead of `None`. A table that includes those columns — e.g.
  OpenTag.Studio's Research CSV export — is now read correctly by `read_table("file.csv")` with **no
  arguments**, including the real observation window (the `T = obs_end - obs_start` denominator of
  the NX/T baseline). Columns that are absent are ignored silently, so files without them fall back
  to the first/last event exactly as before, and passing explicit column names is unchanged.

## 0.1.8 — 2026-07-28

Read SOF-CODER / THEME data directly.

- **`read_sofcoder()`** — ingest a SOF-CODER / THEME `DATANAME, T, Events` data file (Jonsson et al.,
  2006). Each frame's comma-separated multi-criteria codes are exploded into co-timed events, each
  `DATANAME` becomes an `Observation`, and the `:` / `&` markers set the observation window (the NX/T
  denominator). The delimiter is auto-detected (tab or whitespace); an optional `frames_per_second`
  converts frames to milliseconds. This lets tpattern analyse data collected anywhere in the
  SOF-CODER/THEME ecosystem, not only newly-coded tables — complementing `read_table` (one row per
  event) for OpenTag, SportsCode and spreadsheet exports.

## 0.1.7 — 2026-07-27

Readability, and a clearer worked-example flow.

- **`recommend()` output reformatted.** `print(rec)` now prints each setting as its own block — the
  recommended value on its own line, the reason wrapped beneath it — instead of one run-on line. In
  notebooks (Colab/Jupyter), displaying the object (`rec` or `display(rec)`) renders a rich view with
  the **recommended value in bold** and the explanation in normal weight. The plain-text view stays
  markup-free so it can be pasted verbatim.
- `methods_text()` is unchanged (a clean single paragraph for pasting into a manuscript); wrap it
  with `textwrap.fill(...)` for on-screen reading.
- **Worked-example notebook reordered** so the settings drive the analysis: the settings panel now
  precedes the run, and the run, null comparison, and bout-support steps all consume the settings you
  set. Change a setting and re-run to watch the result — including the dendrogram — change.

## 0.1.6 — 2026-07-27

Bug fix.

- **Fix `report()` crash on a single composite pattern.** `patterns_overview` passed a NumPy axes
  array to `pattern_dendrogram` when exactly one composite pattern was present (with a two-column
  grid, `plt.subplots` returns an array even for one plot), raising
  `AttributeError: 'numpy.ndarray' object has no attribute 'plot'`. Now flattens the axes robustly.
  This affected the quickstart and any `report()` call whose calibrated set had one composite.

## 0.1.5 — 2026-07-24

Null comparison: run profile and rotation together and report the difference.

- **`compare_nulls()`** — calibrate one sample under several surrogate nulls and decompose the
  survivors into a *core* (patterns surviving every null: coupling beyond each event type's own
  timing) and, for the profile-vs-rotation pair, a *shell* (rotation-only patterns: co-occurrence
  driven by shared timing, not coordination). The difference between the nulls is the reported
  result, not either null alone. Returns a `NullComparison` (print for a table, or use `.rows()`,
  `.common`, `.unique`).
- **`null_comparison_plot()`** — a grid of which nulls each pattern survives, so the difference
  reads at a glance.
- **advisor** — the null recommendation now states the two questions the nulls answer (rotation:
  is there any temporal structure?; profile: coupling beyond each type's own timing?), so the
  choice is question-driven as well as data-driven.
- **`examples/reproduce_worldcup.py`** — adds the settings-sensitivity table (Table 6) under
  `--calibrate`: the raw count swings with settings while the calibrated headline does not.

## 0.1.4 — 2026-07-22

Correctness: same-instant duplicate handling, and a fully characterised THEME reproduction.

- **`collapse_duplicates`** (default on) — two records of one event type at an identical
  timestamp are collapsed to a single point. In the point process the detector is defined on, the
  unit is (type, time): two records at Δt = 0 occupy one point (no ordering information), and
  retaining both inflates that type's rate in the NX/T baseline without changing window occupancy.
  Collapsing is the treatment consistent with that baseline; it also matches THEME's import. Turn
  it off only where timestamps are coarse enough that same-instant, same-type events may be
  genuinely distinct. Reported by `methods_text()`.
- **Effect on results** — Level-0 event counts now reproduce THEME's exactly on the World Cup data
  (the one affected type was challenge_pressure). The headline calibrated result is unchanged
  (cross-to-goal N = 14, q = .006). Only same-instant-duplicate-adjacent descriptive counts shift.

## 0.1.3 — 2026-07-20

Prevalence is now reported rather than filtered on, and the generated Methods
statement covers every setting that can change a result.

- **Bout support reported** — `patterns_table()` gains `bouts` (distinct observations
  a pattern spans) and `bout_support` (that as a fraction of the sample). Support is a
  prevalence property, not a significance test, so the library reports it and leaves any
  threshold to the reader, who can then apply their own bar instead of trusting a
  pre-applied cut-off. `CalibrationResult` carries `n_observations` so support is
  computable; pass `n_observations=` when tabulating a plain list of patterns.
- **`support_profile()`** — ranked prevalence plot of the calibrated survivors, with
  optional threshold reference lines annotated by how many patterns each would delete.
  `highlight="text"` (or a list) colours patterns whose signature contains that text, so
  the "does a family of events cluster at one end?" question works on any labelling
  scheme; `color_by=` takes a callable for groupings a substring cannot express. Note a
  knee in this profile separates common from rare, not real from chance, so it is a
  prevalence profile and not a selection device.
- **`methods_text()` completed** — now reports `collapse_equivalent`,
  `include_univariate`, and the caps on hierarchy depth and candidate window boundaries,
  and states the reduction switches whether or not they are left at their defaults. The
  de-duplication step was previously omitted from the generated Methods statement even
  though it changes both the reported counts and the size of the correction family.
- **Fix** — `examples/support_sensitivity.py` read its input with the default time unit
  and no observation window, so on millisecond data with real windows it silently
  rescaled every lag and inferred T from the first and last event. It now takes
  `--time-unit`, `--obs-start` and `--obs-end`, reports what it loaded, and warns when
  the window is being inferred.

## 0.1.2 — 2026-07-19

Correctness and transparency pass following external maths-panel review. The
detection changes alter the reported pattern counts (fewer, because perfectly
dependent duplicates are now collapsed); the headline calibrated result is
unchanged.

- **De-duplication of occurrence-equivalent patterns** (`collapse_equivalent`,
  default on) — patterns sharing the same occurrence set (the two directions of a
  co-timed pair, or different bracketings of one chain) are collapsed to a single
  representative before counting and before multiple-comparison correction, so the
  family reflects distinct hypotheses rather than perfectly-dependent duplicates.
  Applied once at the end of `detect()`, so real and surrogate detections collapse
  identically and calibration stays consistent.
- **Deterministic surrogate seeding** — `run_null` now derives its per-method seed
  from a fixed offset (`rotation`/`shuffling`) instead of a salted `hash()`, so runs
  are reproducible across processes.
- **Advisor** — `recommend()` now advises the full data-driven set (frequent-event
  exclusion, minimum occurrence, surrogate null, minimum lag, error-rate control,
  number of surrogates B), each with its rationale and the impact of changing it.
- **Documentation** — every editable setting now carries its mathematical reason and
  the effect of changing it, in the `Config`/`calibrate` docstrings and in the paper's
  settings reference. Family-wise α default (0.005) documented.
- **Fixes** — profile-surrogate probability clamped to [0, 1]; dead code removed;
  `methods_text` version now sourced from the package version (no skew).

## 0.1.1 — 2026-07-16

- Packaging and metadata for the PyPI release (`pip install tpattern`): classifiers,
  project URLs, Zenodo archive DOI. No functional change to detection or calibration.

## 0.1.0 — 2026-07-15

Initial public release.

- **Detection** — faithful reimplementation of the T-pattern algorithm (Magnusson,
  2000): critical-interval test (binomial tail on the NX/T baseline), largest-
  significant-interval free search, greedy one-to-one occurrence matching,
  distinct-token rule, completeness competition, bottom-up hierarchy. Validated
  against fixed occurrence counts.
- **Calibration** — profile-preserving and rotation/shuffle surrogate nulls; per-
  pattern Monte-Carlo empirical p-values; Benjamini–Hochberg FDR and Holm FWER,
  stratified by level.
- **Concurrency** — `min_lag` separates genuine temporal sequence from same-
  timestamp co-occurrence.
- **Diagnostics & advisor** — conditional-uniformity checks; a `recommend()`
  helper that inspects the data and suggests null / min-lag / error-control choices.
- **Reporting** — results tables (with corrected p-values), pattern dendrograms,
  effect-size forest plots, and a one-call `report()`.
- **Input** — a single canonical flat event table via `read_table()`; integrates
  with OpenTag.Studio as a tagging front-end.
- **Synthetic** — ground-truth generators for power / false-positive validation.
