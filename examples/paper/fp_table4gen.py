"""Per-analysis false-positive rate on data with no coupling (Table 2, panel B).

100 independently generated null datasets on the four-type generator of Table 4,
with no frequent-event exclusion so that every event type stays eligible and the
correction family is realistic (about 75 composite patterns per dataset).

Usage: fp_table4gen.py <worker> <of>     (the paper used 6 workers)
"""
from pathlib import Path
import json, os, sys, time
import numpy as np
import tpattern
from tpattern import Config, Observation, calibrate

W, OF = int(sys.argv[1]), int(sys.argv[2])
B, N = 200, 100
ROOT = Path(__file__).resolve().parents[2]
OUT = f'{ROOT}/results/fp_t4_w{W}.json'
os.makedirs(f'{ROOT}/results', exist_ok=True)
CENTRES = {"A": 200, "B": 400, "C": 600, "D": 800}

def synth(seed, n_obs=100, T=1000, rate=1.2, sigma=80):
    rng = np.random.default_rng(seed)
    obs = []
    for k in range(n_obs):
        ev = []
        for name, c in CENTRES.items():
            for _ in range(rng.poisson(rate)):
                ev.append((int(np.clip(round(rng.normal(c, sigma)), 0, T)), name))
        ev.sort()
        obs.append(Observation(name=f"o{k}", start=0, end=T, events=ev))
    return obs

rows, t0 = [], time.time()
for k in range(W, N, OF):
    ts = time.time()
    res = calibrate(synth(1000 + k), Config(exclude_events=[], min_lag=1),
                    null="profile", B=B, q_target=0.05, seed=7)
    comps = [c for c in res.real if c.level >= 1]
    row = dict(seed=1000 + k, detected=len(comps),
               fdr=len(res.kept("fdr")),
               fwer=sum(1 for c in comps if c.fwer_keep))
    rows.append(row)
    print(f"w{W} seed{row['seed']}: det={row['detected']} fdr={row['fdr']} "
          f"({time.time()-ts:.1f}s/ds)", flush=True)
    json.dump(dict(worker=W, of=OF, version=tpattern.__version__, B=B,
                   elapsed_s=round(time.time()-t0, 1), rows=rows), open(OUT, 'w'), indent=2)
print(f"w{W} DONE {len(rows)} datasets in {(time.time()-t0)/60:.1f} min", flush=True)
