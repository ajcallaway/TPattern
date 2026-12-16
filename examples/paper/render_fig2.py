"""Re-render tutorial Figure 2 from the saved B=2000 correct-load calibration."""
import pickle, sys, os
sys.path.insert(0, '/Users/acallaway/Documents/Research/tpattern')
import tpattern
from tpattern.viz import support_profile

PKL = '/Users/acallaway/Documents/Research/tpattern/results/nongoals_B2000_correctload.pkl'
OUT = '/Users/acallaway/Documents/Research/tpattern/results/figs'
os.makedirs(OUT, exist_ok=True)
res = pickle.load(open(PKL, 'rb'))
print("tpattern", tpattern.__version__)
print("n_observations:", getattr(res, 'n_observations', None))
kept = res.kept('fdr')
print("kept (BH):", len(kept))

for ext in ("png", "svg"):
    shown = support_profile(res, f"{OUT}/tutorial_fig2_support_B2000.{ext}",
                            title=None, highlight="LooseBall",
                            mark_thresholds=(0.10, 0.25), max_rows=25)
print("rendered", len(shown), "bars ->", OUT)

# caption data, rebuilt from the same object the figure was drawn from
n_obs = res.n_observations
rows = []
for c in kept:
    p = c.pattern
    bouts = len({i.obs for i in p.instances})
    rows.append((p.signature(), p.N, bouts, bouts / n_obs,
                 getattr(c, 'fdr_q', None), getattr(c, 'fdr_q_by', None), p.level))
rows.sort(key=lambda r: -r[3])
print(f"\n{'#':>3} {'N':>4} {'bouts':>6} {'support':>8} {'q_BH':>7} {'q_BY':>7} {'lvl':>3}  signature")
for i, r in enumerate(rows, 1):
    print(f"{i:>3} {r[1]:>4} {r[2]:>6} {r[3]:>7.3%} {r[4]:>7.4f} {r[5]:>7.4f} {r[6]:>3}  {r[0]}")

sups = [r[3] for r in rows]
for thr in (0.02, 0.10, 0.25):
    print(f"\nthreshold {thr:.0%} would delete {sum(1 for s in sups if s < thr)} of {len(sups)}")
best = min(rows, key=lambda r: r[4])
print(f"\nstrongest q_BH: {best[4]:.4f} at support {best[3]:.3%}  ({best[0]})")
top2 = rows[:2]
print(f"two most widespread: q_BH {top2[0][4]:.4f} ({top2[0][3]:.3%}), {top2[1][4]:.4f} ({top2[1][3]:.3%})")
lb = [r for r in rows if 'looseball' in r[0].lower()]
print(f"looseball patterns: {len(lb)}, support range {max(r[3] for r in lb):.3%} down to {min(r[3] for r in lb):.3%}")
