"""Validation paper Figure 3: recovery of a planted pattern vs its occurrence count.

Eight planting levels, 100 simulations each, 95% Wilson bands. No title (the
caption does that job); colour-blind-safe pairing; PNG and SVG at 600 dpi.
"""
import json, glob, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rows = []
for f in sorted(glob.glob('/Users/acallaway/Documents/Research/tpattern/results/powercurve_B200_w*.json')):
    rows += json.load(open(f))['rows']
rows.sort(key=lambda r: r['meanN'])

def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / d
    return max(0.0, c-h), min(1.0, c+h)

N   = [r['meanN'] for r in rows]
bh  = [100*r['p_fdr']  for r in rows]
hol = [100*r['p_fwer'] for r in rows]
bhL, bhU   = zip(*[tuple(100*x for x in wilson(r['n_fdr'],  r['K'])) for r in rows])
holL, holU = zip(*[tuple(100*x for x in wilson(r['n_fwer'], r['K'])) for r in rows])

# Okabe-Ito: blue and vermillion, distinguishable under all three dichromacies
BLUE, VERM = "#0072B2", "#D55E00"
fig, ax = plt.subplots(figsize=(6.0, 4.2), dpi=600)

ax.fill_between(N, bhL, bhU, color=BLUE, alpha=0.18, lw=0, zorder=2)
ax.fill_between(N, holL, holU, color=VERM, alpha=0.18, lw=0, zorder=2)
ax.plot(N, bh,  "-o", color=BLUE, lw=1.8, ms=4.6, zorder=4,
        label="false-discovery control (Benjamini-Hochberg, q ≤ .05)")
ax.plot(N, hol, "-s", color=VERM, lw=1.8, ms=4.4, zorder=4,
        label="family-wise control (Holm, α = .005)")

ax.axhline(80, color="#555555", lw=0.9, ls=(0, (4, 3)), zorder=1)
ax.text(63.6, 81.4, "80%", fontsize=7.6, color="#555555", va="bottom", ha="right")
for x, col in ((30.5, BLUE), (56.8, VERM)):
    ax.plot([x], [80], marker="v", ms=5.2, color=col, zorder=5, clip_on=False)
    ax.annotate(f"N ≈ {x:.0f}", xy=(x, 80), xytext=(x, 88),
                ha="center", fontsize=7.4, color=col,
                arrowprops=dict(arrowstyle="-", color=col, lw=0.8))

ax.set_xlabel("occurrences of the planted pattern, N", fontsize=9.5)
ax.set_ylabel("planted pattern recovered (% of 100 simulations)", fontsize=9.5)
ax.set_xlim(5, 64); ax.set_ylim(-3, 103)
ax.set_xticks(N); ax.set_xticklabels([f"{int(n)}" for n in N], fontsize=8.2)
ax.set_yticks(range(0, 101, 20)); ax.tick_params(labelsize=8.2)
ax.grid(axis="y", alpha=0.22, lw=0.6, zorder=0)
ax.spines[["top", "right"]].set_visible(False)
ax.legend(fontsize=8.0, frameon=False, loc="upper left", handlelength=2.1)
fig.tight_layout()

out = '/Users/acallaway/Documents/Research/tpattern/results/figs/validation_fig3_powercurve'
for ext in ("png", "svg"):
    fig.savefig(f"{out}.{ext}", dpi=600, bbox_inches="tight")
print("wrote", out + ".png / .svg")
for r in rows:
    print(f"  N={r['meanN']:5.1f}  BH {100*r['p_fdr']:5.1f}%  Holm {100*r['p_fwer']:5.1f}%")
