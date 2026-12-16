"""Verify Table 2's note: does the recovery generator really return exactly one
composite pattern (family size m = 1) at every grid point?

Also record WHY the two arms of the synthetic validation differ so much: with
bg_rate = 2.5 every background type averages above the 1.5 frequent-event
threshold, so Config(min_lag=1) leaves only the two planted types eligible.
The false-positive arm passes exclude_events=[] and so keeps all ten.
"""
import sys, json
sys.path.insert(0, '/Users/acallaway/Documents/Research/tpattern')
import tpattern
from tpattern import Config
from tpattern.detect import Engine
from tpattern.synthetic import SyntheticSpec, make_dataset

print("tpattern", tpattern.__version__, flush=True)
N, T, TYPES, RATE, JIT, LAG, SEED = 300, 6000, 8, 2.5, 200, 1500, 7
fracs = [0.03, 0.05, 0.06, 0.07, 0.10, 0.13, 0.15, 0.20]
res = {"version": tpattern.__version__, "recovery_arm": [], "fp_arm": []}

print(f"\nRECOVERY ARM  Config(min_lag=1)  -- the advisor rule applies", flush=True)
print(f"{'frac':>6}{'composites':>12}{'levels':>22}  excluded", flush=True)
for f in fracs:
    obs, truth = make_dataset(SyntheticSpec(n_seq=N, T=T, bg_types=TYPES, bg_rate=RATE,
                                            planted=[("A", 0), ("B", LAG)],
                                            plant_fraction=f, jitter=JIT, seed=SEED+1000))
    eng = Engine(obs, Config(min_lag=1))
    pats = [p for p in eng.detect() if p.level >= 1]
    lv = {}
    for p in pats: lv[p.level] = lv.get(p.level, 0) + 1
    exc = sorted(getattr(eng, 'excluded', []) or [])
    row = dict(frac=f, composites=len(pats), per_level=lv, excluded=exc,
               truth=truth, truth_detected=any(p.signature()==truth for p in pats))
    res["recovery_arm"].append(row)
    print(f"{f:>6.2f}{len(pats):>12}{str(lv):>22}  {','.join(exc) or '-'}", flush=True)

print(f"\nFALSE-POSITIVE ARM  Config(exclude_events=[], min_lag=1)", flush=True)
for f in (0.0,):
    obs, truth = make_dataset(SyntheticSpec(n_seq=N, T=T, bg_types=TYPES, bg_rate=RATE,
                                            planted=[], plant_fraction=0.0,
                                            jitter=JIT, seed=SEED+1000))
    for label, cfg in (("advisor rule", Config(min_lag=1)),
                       ("exclude_events=[]", Config(exclude_events=[], min_lag=1))):
        eng = Engine(obs, cfg)
        pats = [p for p in eng.detect() if p.level >= 1]
        exc = sorted(getattr(eng, 'excluded', []) or [])
        res["fp_arm"].append(dict(label=label, composites=len(pats), excluded=exc))
        print(f"  {label:<20} composites={len(pats):>4}  excluded: {','.join(exc) or '-'}", flush=True)

json.dump(res, open('/Users/acallaway/Documents/Research/tpattern/results/recovery_family.json','w'), indent=2)
print("\nsaved results/recovery_family.json", flush=True)
