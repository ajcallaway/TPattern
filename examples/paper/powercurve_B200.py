"""Recovery power curve (Table 2, panel A and Figure 3).

Eight planting levels, 100 simulations each, B = 200. Unlike
examples/validate_synthetic.py, which holds the calibration seed constant across
replicates, this draws an independent dataset seed AND an independent
calibration seed for every simulation, so the Monte-Carlo error is not shared
across the replicates the Wilson intervals are computed from.

Usage: powercurve_B200.py <worker> <of>     (the paper used 4 workers)
"""
from pathlib import Path
import json, os, sys, time
import tpattern
from tpattern import Config, calibrate
from tpattern.synthetic import SyntheticSpec, make_dataset

W, OF = int(sys.argv[1]), int(sys.argv[2])
B, K = 200, 100
FRACS = [0.03, 0.05, 0.06, 0.07, 0.10, 0.13, 0.15, 0.20]
ROOT = Path(__file__).resolve().parents[2]
OUT = f'{ROOT}/results/powercurve_B200_w{W}.json'
os.makedirs(f'{ROOT}/results', exist_ok=True)
N_SEQ, T, TYPES, RATE, JIT, LAG, SEED = 300, 6000, 8, 2.5, 200, 1500, 7

def recover(frac, k):
    spec = SyntheticSpec(n_seq=N_SEQ, T=T, bg_types=TYPES, bg_rate=RATE,
                         planted=[("A", 0), ("B", LAG)], plant_fraction=frac,
                         jitter=JIT, seed=SEED + 1000 + k)
    obs, truth = make_dataset(spec)
    r = calibrate(obs, Config(min_lag=1), null="profile", B=B,
                  q_target=0.05, seed=10_000 + 97 * k)
    got = {c.pattern.signature(): c for c in r.real}.get(truth)
    return (bool(got and got in r.kept("fdr")),
            bool(got and got in r.kept("fwer")))

rows, t0 = [], time.time()
for f in FRACS[W::OF]:
    ts = time.time()
    n_fdr = n_fwer = 0
    for k in range(K):
        a, b = recover(f, k)
        n_fdr += a; n_fwer += b
    rows.append(dict(frac=f, meanN=round(N_SEQ * f, 1), K=K, B=B,
                     n_fdr=n_fdr, n_fwer=n_fwer,
                     p_fdr=n_fdr / K, p_fwer=n_fwer / K))
    print(f"w{W} frac={f}: meanN={N_SEQ*f:.1f} fdr={n_fdr}/{K} fwer={n_fwer}/{K} "
          f"({(time.time()-ts)/60:.1f} min)", flush=True)
    json.dump(dict(worker=W, of=OF, version=tpattern.__version__, B=B, K=K,
                   calibration_seed="10000 + 97*k, independent per replicate",
                   dataset_seed="7 + 1000 + k",
                   elapsed_s=round(time.time()-t0, 1), rows=rows), open(OUT, 'w'), indent=2)
print(f"w{W} DONE {len(rows)} fractions in {(time.time()-t0)/60:.1f} min", flush=True)
