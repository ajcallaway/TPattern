"""Count vs signature-matched strength on the validation paper's synthetic arms (0.1.18).

Every replicate is ONE calibrate() call; both statistics are read off the same
surrogates (Calibrated.*_count and *_sigstrength), so the comparison is paired.

  power : Table 2 panel A / Figure 3 recovery grid, exactly powercurve_B200.py
          (8 planting fractions x K simulations, B = 200, dataset seed 7+1000+k,
          calibration seed 10000+97k, Config(min_lag=1), profile null, q = .05).
  fp    : the per-analysis null arm, exactly fp_strata.py (100 null datasets from
          the four-type generator, seed 3000+17k, calibration seed 400001+37k,
          Config(exclude_events=[], min_lag=1), B = 200).

Usage: strength_sims.py power|fp [--K 100] [--jobs 6]
Writes results/strength_<mode>_B200.json after every finished replicate.
"""
import argparse, json, math, os, sys, time
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np                                           # noqa: E402
import tpattern                                              # noqa: E402
from tpattern import Config, Observation, calibrate          # noqa: E402
from tpattern.synthetic import SyntheticSpec, make_dataset   # noqa: E402

B = 200
FRACS = [0.03, 0.05, 0.06, 0.07, 0.10, 0.13, 0.15, 0.20]
N_SEQ, T, TYPES, RATE, JIT, LAG, SEED = 300, 6000, 8, 2.5, 200, 1500, 7
CENTRES = {"A": 200, "B": 400, "C": 600, "D": 800}
SFX = {"count": "_count", "strength": "_sigstrength"}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 4), round(c + h, 4))


def power_task(arg):
    frac, k = arg
    t0 = time.time()
    spec = SyntheticSpec(n_seq=N_SEQ, T=T, bg_types=TYPES, bg_rate=RATE,
                         planted=[("A", 0), ("B", LAG)], plant_fraction=frac,
                         jitter=JIT, seed=SEED + 1000 + k)
    obs, truth = make_dataset(spec)
    r = calibrate(obs, Config(min_lag=1), null="profile", B=B, q_target=0.05,
                  seed=10_000 + 97 * k)
    got = {c.pattern.signature(): c for c in r.real}.get(truth)
    row = dict(frac=frac, k=k, detected=len(r.real), truth_detected=got is not None,
               truth_N=got.N if got else None, truth_level_m=(
                   sum(1 for c in r.real if c.level == got.level) if got else None),
               s=round(time.time() - t0, 1))
    for st, sfx in SFX.items():
        row[st] = dict(
            bh=bool(got and getattr(got, "fdr_q" + sfx) <= 0.05),
            by=bool(got and getattr(got, "fdr_q_by" + sfx) <= 0.05),
            holm=bool(got and getattr(got, "fwer_keep" + sfx)),
            p=getattr(got, "p_emp" + sfx) if got else None,
            q=getattr(got, "fdr_q" + sfx) if got else None)
    return row


def synth(seed, n_obs=100, T=1000, rate=1.2):      # verbatim from fp_strata.py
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


def bh(ps, q=0.05):                                 # verbatim from fp_strata.py
    m = len(ps)
    if m == 0: return set()
    order = sorted(range(m), key=lambda i: ps[i])
    kmax = 0
    for rank, i in enumerate(order, 1):
        if ps[i] <= rank * q / m:
            kmax = rank
    return set(order[:kmax])


def fp_task(k):
    t0 = time.time()
    res = calibrate(synth(3000 + 17 * k), Config(exclude_events=[], min_lag=1),
                    null="profile", B=B, q_target=0.05, seed=400_001 + 37 * k)
    comps = [c for c in res.real if c.level >= 1]
    row = dict(k=k, detected=len(comps), levels=len({c.level for c in comps}),
               s=round(time.time() - t0, 1))
    for st, sfx in SFX.items():
        ps = [getattr(c, "p_emp" + sfx) for c in comps]
        row[st] = dict(
            bh=sum(1 for c in comps if getattr(c, "fdr_q" + sfx) <= 0.05),
            by=sum(1 for c in comps if getattr(c, "fdr_q_by" + sfx) <= 0.05),
            holm=sum(1 for c in comps if getattr(c, "fwer_keep" + sfx)),
            pooled_bh=len(bh(ps)),
            n_at_floor=sum(1 for p in ps if abs(p - 1 / (B + 1)) < 1e-12))
    return row


def summarise_power(rows, K):
    out = []
    for f in FRACS:
        rr = [r for r in rows if r["frac"] == f]
        if not rr:
            continue
        e = dict(frac=f, meanN=round(N_SEQ * f, 1), K_done=len(rr),
                 complete=len(rr) == K,
                 truth_detected=sum(r["truth_detected"] for r in rr))
        for st in SFX:
            for m in ("bh", "by", "holm"):
                n = sum(r[st][m] for r in rr)
                e[f"{st}_{m}"] = n
                e[f"{st}_{m}_pct"] = round(100 * n / len(rr), 1)
                e[f"{st}_{m}_wilson95"] = wilson(n, len(rr))
        out.append(e)
    return out


def summarise_fp(rows):
    n = len(rows)
    e = dict(n_analyses=n)
    for st in SFX:
        for m in ("bh", "by", "holm", "pooled_bh"):
            k = sum(1 for r in rows if r[st][m] >= 1)
            e[f"{st}_{m}_any"] = k
            e[f"{st}_{m}_pct"] = round(100 * k / n, 1) if n else None
            e[f"{st}_{m}_wilson95"] = wilson(k, n)
    return e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["power", "fp"])
    ap.add_argument("--K", type=int, default=100)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--part", type=str, default="")
    ap.add_argument("--ks", type=str, default=None,
                    help="fp helper: comma-separated k list, written to a _part file")
    a = ap.parse_args()
    out = ROOT / "results" / f"strength_{a.mode}_B{B}.json"
    tasks = ([(f, k) for k in range(a.K) for f in FRACS] if a.mode == "power"
             else list(range(a.K)))
    if a.ks:
        tasks = [int(x) for x in a.ks.split(",")]
        out = ROOT / "results" / f"strength_{a.mode}_B{B}_part{a.part}.json"
    fn = power_task if a.mode == "power" else fp_task
    rows, t0 = [], time.time()
    with Pool(a.jobs) as pool:
        for row in pool.imap_unordered(fn, tasks):
            rows.append(row)
            summ = summarise_power(rows, a.K) if a.mode == "power" else summarise_fp(rows)
            json.dump(dict(mode=a.mode, B=B, K=a.K, tasks_total=len(tasks),
                           tasks_done=len(rows), complete=len(rows) == len(tasks),
                           version=tpattern.__version__,
                           elapsed_s=round(time.time() - t0, 1), summary=summ,
                           rows=sorted(rows, key=lambda r: (r.get("frac", 0), r["k"]))),
                      open(out, "w"), indent=1)
            print(len(rows), "/", len(tasks), {x: row[x] for x in row if x not in ("count", "strength")},
                  "count", row["count"], "strength", row["strength"], flush=True)
    print("DONE", f"{(time.time()-t0)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
