# Run tpattern in Google Colab — no installation, no coding

Find recurring temporal patterns in any sequence of timed, labelled events —
sport, behaviour, clinical or physiological logs, interaction data — test them
against chance, and get a plain-English report. All in your browser.

## Open a notebook

Click the badge in the [main README](../README.md#three-ways-to-use-it), or in Colab
use **File → Upload notebook** and choose one of:

- **`tpattern_guided_analysis.ipynb`** — recommended. Installs tpattern from PyPI,
  so you always get the latest release.
- **`tpattern_guided_analysis_offline.ipynb`** — no install, nothing to download: the
  package source is bundled inside the notebook itself, so it runs standalone. This
  is deliberate, and it is the whole point of this notebook: it works on locked-down
  machines, behind restrictive networks, and anywhere `pip` is unavailable. Do not
  "fix" it by replacing the bundle with an install step. The trade-off is that the
  bundle is a **snapshot**, so it must be rebuilt on every release (see below).
- **`tpattern_worked_example.ipynb`** — the companion to the tutorial paper. Runs the
  worked example (load → inspect → recommend → calibrate → report) on the shipped
  World Cup goal sequences, cell by cell, so you can follow the analysis and then
  swap in your own data.

## What happens

The notebook opens a guided panel — four steps:

1. **Upload** your events CSV (one row per event: `observation, event, start`).
2. **Inspect** — the tool checks your data and shows what it recommends, and *why*.
3. The recommended **settings appear**, pre-set from your data (override if you wish).
4. **Run** — you get, inline and as a downloadable zip:
   - a colour-coded results table with a plain-English verdict for every pattern
     (🟢 robust · 🟡 borderline · ⚪ likely chance),
   - the pattern dendrograms,
   - the code to redraw or restyle them,
   - a ready-to-paste **Methods** paragraph.

## Data format

One row per event. See [`../SCHEMA.md`](../SCHEMA.md). No data of your own yet? Try
[`../data/worldcup_goals.csv`](../data/worldcup_goals.csv) — select **ms** for the
time unit.

---

## Maintainers — release checklist for this folder

The offline notebook carries its own copy of the source, so it does **not** update
when you release. It has gone stale before: the bundle sat at 0.1.14 through both the
0.1.15 and 0.1.16 releases, meaning it silently predated Benjamini-Yekutieli while the
concept DOI printed inside it resolved to the current version.

On every release, in this order:

1. `python colab/build_offline_notebook.py` — rebuild the bundled source.
2. Pin `tpattern_worked_example.ipynb` to the released version, in **both** places:
   the `pip install` and the `git clone --branch`. It is the reproduction artefact for
   the tutorial paper and must print the numbers that paper reports.
3. Leave `tpattern_guided_analysis.ipynb` unpinned. It is a tool, not a reproduction.
4. Commit the rebuilt notebook *before* tagging, so the tag and the archive contain it.
