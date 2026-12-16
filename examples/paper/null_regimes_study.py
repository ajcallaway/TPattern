"""Table 3 (surrogate-null calibration by timing regime), as a study rather than six single-dataset counts.

An earlier draft's table reported one number per (regime, null) cell, all from one
dataset at one fixed seed (examples/validate_null_choice.py, seed=42), and its
rotation cells are not produced by that script at all. The "profile null blind
spot in the co-located regime" (22 of 210) therefore rests on a single draw,
and the 100-dataset study on the separated generator showed the per-dataset
survivor count is extremely variable (0 to 15).

This runs K independent datasets per cell, all three nulls, both regimes, and
reports the per-analysis false-positive rate and the realised false-discovery
proportion with Wilson intervals.

Usage: null_regimes_study.py <worker> <of> <K>
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import tpattern
from tpattern import Config, Observation, calibrate

W, OF, K = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
B = 200
OUT = f'{ROOT}/results/nullreg_w{W}.json'
os.makedirs(f'{ROOT}/results', exist_ok=True)

SEPARATED = {"A": 200, "B": 400, "C": 600, "D": 800}
CO_LOCATED = {t: 500 for t in "ABCD"}

def synth(centres, *, n_obs=100, T=1000, rate=1.2, seed=42):
    """Identical to examples/validate_null_choice.synth, seed varied per replicate."""
    rng = np.random.default_rng(seed)
    obs = []
    for k in range(n_obs):
        events = []
        for ev, c in centres.items():
            for _ in range(rng.poisson(rate)):
                events.append((int(np.clip(round(rng.normal(c, 80)), 0, T)), ev))
        events.sort()
        obs.append(Observation(name=f"o{k}", start=0, end=T, events=events))
    return obs

cells = [(rg, nl) for rg in ("separated", "co_located")
                  for nl in ("profile", "rotation", "shuffle")]
centres = {"separated": SEPARATED, "co_located": CO_LOCATED}

rows = []
t0 = time.time()
# each worker takes every OF-th (dataset, cell) job so the load spreads evenly
jobs = [(k, rg, nl) for k in range(K) for (rg, nl) in cells]
mine = jobs[W::OF]
for i, (k, rg, nl) in enumerate(mine):
    ts = time.time()
    obs = synth(centres[rg], seed=5000 + 13 * k)
    res = calibrate(obs, Config(exclude_events=[], min_lag=1),
                    null=nl, B=B, q_target=0.05, seed=90_001 + 211 * k)
    det = len([c for c in res.real if c.level >= 1])
    bh = len(res.kept("fdr"))
    holm = len([c for c in res.real if c.level >= 1 and c.fwer_keep])
    by = len([c for c in res.real if c.level >= 1 and c.fdr_q_by <= 0.05])
    rows.append(dict(k=k, regime=rg, null=nl, detected=det, bh=bh, by=by, holm=holm))
    print(f"w{W} {rg:11s} {nl:8s} k={k:2d}: det={det:4d} bh={bh:4d} by={by:4d} "
          f"holm={holm:3d} ({time.time()-ts:.0f}s)", flush=True)
    json.dump(dict(worker=W, of=OF, K=K, B=B, version=tpattern.__version__,
                   elapsed_s=round(time.time()-t0, 1), rows=rows),
              open(OUT, 'w'), indent=2)
print(f"w{W} DONE {len(rows)} runs in {(time.time()-t0)/60:.1f} min", flush=True)
