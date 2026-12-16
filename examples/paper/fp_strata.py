"""Why does a quarter of null analyses yield a Benjamini-Hochberg survivor when
each family is corrected at q = .05?

On data where every hypothesis is null, every survivor is a false discovery, so
the realised false-discovery proportion is 1 whenever there is any survivor, and
BH's FDR equals P(at least one survivor). Measuring that at 25% against a
nominal 5% needs an explanation. Two candidates, both testable here:

  (a) STRATIFICATION. Correction is applied within hierarchical level, so an
      analysis spanning L levels gets up to L independent chances at 5%.
  (b) MONTE-CARLO FLOOR TIES. At B = 200 many empirical p-values sit at the
      floor 1/(B+1); BH on k p-values tied at p0 returns q = p0*m/k, so a large
      tie group passes or fails en bloc rather than one at a time.

Records per dataset: detection and survivors per level, survivors under a
POOLED correction across all levels, and the size of the floor tie group.

Usage: fp_strata.py <worker> <of> <n_datasets>
"""
import json, os, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np
import tpattern
from tpattern import Config, Observation, calibrate

W, OF, N = int(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
B = 200
OUT = f'{ROOT}/results/fpstrata_w{W}.json'
os.makedirs(f'{ROOT}/results', exist_ok=True)
CENTRES = {"A": 200, "B": 400, "C": 600, "D": 800}   # the Table 4 generator

def synth(seed, n_obs=100, T=1000, rate=1.2):
    rng = np.random.default_rng(seed)
    obs = []
    for k in range(n_obs):
        ev = []
        for name, c in CENTRES.items():
            for _ in range(rng.poisson(rate)):
                ev.append((int(np.clip(round(rng.normal(c, 80)), 0, T)), name))
        ev.sort()
        obs.append(Observation(name=f"o{k}", start=0, end=T, events=ev))
    return obs

def bh(ps, q=0.05):
    """Return the indices rejected by Benjamini-Hochberg at level q."""
    m = len(ps)
    if m == 0: return set()
    order = sorted(range(m), key=lambda i: ps[i])
    kmax = 0
    for rank, i in enumerate(order, 1):
        if ps[i] <= rank * q / m:
            kmax = rank
    return set(order[:kmax])

rows, t0 = [], time.time()
for k in range(W, N, OF):
    ts = time.time()
    res = calibrate(synth(3000 + 17 * k), Config(exclude_events=[], min_lag=1),
                    null="profile", B=B, q_target=0.05, seed=400_001 + 37 * k)
    comps = [c for c in res.real if c.level >= 1]
    by_level = {}
    for c in comps:
        by_level.setdefault(c.level, []).append(c)
    strat = {lv: dict(m=len(v), surv=sum(1 for c in v if c.fdr_q <= 0.05))
             for lv, v in by_level.items()}
    ps = [c.p_emp for c in comps]
    pooled = len(bh(ps))
    floor = 1.0 / (B + 1)
    n_floor = sum(1 for p in ps if abs(p - floor) < 1e-9)
    row = dict(k=k, detected=len(comps), levels=len(by_level),
               strat_total=sum(s['surv'] for s in strat.values()),
               pooled=pooled, n_at_floor=n_floor,
               holm=sum(1 for c in comps if c.fwer_keep),
               per_level={str(lv): s for lv, s in sorted(strat.items())})
    rows.append(row)
    print(f"w{W} k={k:3d}: det={row['detected']:4d} L={row['levels']} "
          f"strat={row['strat_total']:3d} pooled={pooled:3d} floor={n_floor:4d} "
          f"holm={row['holm']} ({time.time()-ts:.0f}s)", flush=True)
    json.dump(dict(worker=W, of=OF, N=N, B=B, version=tpattern.__version__,
                   elapsed_s=round(time.time()-t0, 1), rows=rows),
              open(OUT, 'w'), indent=2)
print(f"w{W} DONE {len(rows)} in {(time.time()-t0)/60:.1f} min", flush=True)
