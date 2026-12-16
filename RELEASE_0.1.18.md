# Release 0.1.18

Prepared 16 December 2026. Everything local is done; the three outward-facing steps
need your credentials and are listed in order.

## State as prepared

- Commit `027ed94`, tag `v0.1.18` (annotated), on `main`.
- Test suite: **77 passed** before committing.
- `dist/tpattern-0.1.18-py3-none-any.whl` and `dist/tpattern-0.1.18.tar.gz` built from
  that commit. `twine check` passes on both. The wheel installs into a clean virtual
  environment, imports, reports `0.1.18`, and exposes `calibrate(statistic=...)`.
- `tests/test_statistic_option.py` was untracked and is now committed. The changelog
  cites it as pinning the unchanged default, so the release would otherwise have made
  a claim about a test that was not in the repository.

## Not done, and why

- **Not pushed.** `git push` and `git push --tags` are yours.
- **Not uploaded to the Python Package Index.** There is no `~/.pypirc` and no twine
  or index environment variables on this machine, so there are no credentials here.
- **No GitHub release, so no Zenodo version identifier.** `gh` is not installed. The
  identifier is minted by the GitHub-to-Zenodo webhook when the release is published,
  so this is the step the three manuscripts are waiting on.

## Both pre-push questions are now resolved

1. **`reproduce_worldcup.py` needed no code change.** Its current `Config()` default
   reproduces the documented aggregates exactly: Level 1 goals 18 against THEME 15,
   non-goals 63 against 64, defensive recovery 30 against 80. An earlier suggestion to
   set `collapse_equivalent=False` there was wrong and was withdrawn, because it makes the
   non-goals agreement worse (80 against 64) and because collapsing is the better treatment
   anyway: occurrence-identical patterns are perfectly dependent, so counting them
   separately inflates both the pattern count and the multiple-comparison family.

   What the script genuinely cannot regenerate is the Section 3.1 **per-pattern**
   comparison, because THEME's per-pattern export was never retained. That was settled in
   October and the chosen position is to report those figures from the recorded run and
   deposit the inputs. The validation paper's Availability section now says so explicitly
   rather than implying the deposit regenerates them.

2. **The version label is fixed.** The script said "THEME 8" in three places. The deposit
   README says the counts were "produced in the THEME Edu v6 interface", the archive is
   `THEME_Edu_v6_inputs.zip`, the manuscript says Edu v6 and the 0.1.16 commit message says
   "deposit the THEME Edu v6 comparison inputs", so the script was the outlier. All three
   now read "THEME Edu v6".

Still open, and a smaller call: 58 files, about 2 MB, remain untracked under `results/`,
including the `fpstrata_w*.json` shards the validation paper's false-survivor counts come
from. The repository tracks 6 selected results files today, so the convention is chosen
outputs rather than every shard. Decide whether the evidence shards go into the repository,
the Zenodo archive only, or both.

## Steps

```sh
cd ~/Documents/Research/tpattern
git push origin main
git push origin v0.1.18
python3 -m twine upload dist/tpattern-0.1.18-py3-none-any.whl dist/tpattern-0.1.18.tar.gz
```

Then publish the GitHub release for `v0.1.18`, which triggers Zenodo and mints the
version identifier.

## After the release, paste the identifier into these

Three manuscripts carry a placeholder for it:

- validation reference list, `[v0.1.18 DOI at release]`, and the same note in Availability
- tutorial reference list, `[v0.1.18 DOI at release]`
- applied reference list, `version DOI to be minted at release`

Then check that these resolve, which is the test the tutorial's whole claim rests on:

```sh
curl -sI https://pypi.org/project/tpattern/0.1.18/ | head -1
for u in \
  "https://raw.githubusercontent.com/ajcallaway/TPattern/v0.1.18/colab/tpattern_worked_example.ipynb" ; do
  curl -sI "$u" | head -1
done
```

and open the three Colab links from a logged-out browser, since a signed-in session can
mask a permissions problem.

## R interface and CRAN

`r/DESCRIPTION` still needs its version bumped to match before the CRAN resubmission,
which is a separate task from this release.
