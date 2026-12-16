"""Pool the worker shards in results/ into the paper's summary cells.

  Table 3   null_regimes_study.py shards  (results/nullreg_w*.json)
            -> share of detected patterns surviving BH at q <= .05 per (regime, null),
               with 95% Wilson intervals, and the share of analyses admitting any
  Table 2B  fp_strata.py shards           (results/fpstrata_w*.json)
            -> per-analysis false-positive rate under the per-level stratification,
               under a pooled correction and under Holm; mean strata and composites

Run from anywhere:  python examples/paper/summarise_results.py
Writes results/nullreg_summary.json and results/fpstrata_summary.json and prints
the cells. The Wilson interval is the one the paper reports.
"""
import glob, json, math, sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results"


def wilson(k, n, z=1.959964):
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def rows_of(pattern):
    rows, version = [], None
    for f in sorted(glob.glob(str(RES / pattern))):
        d = json.load(open(f))
        rows += d["rows"]
        version = d.get("version", version)
    return rows, version


def table3():
    rows, version = rows_of("nullreg_w*.json")
    if not rows:
        print("Table 3: no results/nullreg_w*.json shards"); return
    agg = defaultdict(lambda: dict(K=0, det=0, bh=0, by=0, any_bh=0))
    for r in rows:
        a = agg[f"{r['regime']}|{r['null']}"]
        a["K"] += 1; a["det"] += r["detected"]; a["bh"] += r["bh"]; a["by"] += r["by"]
        a["any_bh"] += r["bh"] > 0
    out = {}
    print(f"Table 3 ({len(rows)} calibrations, tpattern {version})")
    for key, a in sorted(agg.items()):
        lo, hi = wilson(a["bh"], a["det"]); plo, phi = wilson(a["any_bh"], a["K"])
        out[key] = dict(K=a["K"], det=a["det"], bh=a["bh"], surv=100 * a["bh"] / a["det"],
                        lo=100 * lo, hi=100 * hi, by=100 * a["by"] / a["det"],
                        per_an=100 * a["any_bh"] / a["K"], plo=100 * plo, phi=100 * phi)
        o = out[key]
        print(f"  {key:22s} BH {o['surv']:5.1f}% [{o['lo']:.1f}, {o['hi']:.1f}]   "
              f"BY {o['by']:5.1f}%   analyses admitting any: {o['per_an']:3.0f}% "
              f"[{o['plo']:.0f}, {o['phi']:.0f}]")
    json.dump(out, open(RES / "nullreg_summary.json", "w"), indent=2)


def table2b():
    rows, version = rows_of("fpstrata_w*.json")
    if not rows:
        print("Table 2B: no results/fpstrata_w*.json shards"); return
    n = len(rows)
    strat = sum(r["strat_total"] > 0 for r in rows)
    pooled = sum(r["pooled"] > 0 for r in rows)
    holm = sum(r["holm"] > 0 for r in rows)
    levels = sum(r["levels"] for r in rows) / n
    det = sum(r["detected"] for r in rows) / n
    strata = sum(len(r["per_level"]) for r in rows)
    strata_hit = sum(1 for r in rows for v in r["per_level"].values() if v["surv"] > 0)
    hyps = sum(v["m"] for r in rows for v in r["per_level"].values())
    surv = sum(v["surv"] for r in rows for v in r["per_level"].values())
    out = dict(n=n, strat=strat, pooled=pooled, holm=holm, levels=levels, det=det,
               strata=strata, strata_with_survivor=strata_hit, hypotheses=hyps,
               survivors=surv, version=version)
    print(f"Table 2 panel B ({n} null analyses, tpattern {version})")
    print(f"  analyses admitting >= 1 pattern: per-level BH {strat}/{n}, pooled BH "
          f"{pooled}/{n}, Holm {holm}/{n}; mean levels {levels:.2f}, mean composites {det:.1f}")
    print(f"  strata with a survivor {strata_hit} of {strata}; survivors {surv} of "
          f"{hyps} hypotheses")
    json.dump(out, open(RES / "fpstrata_summary.json", "w"), indent=2)


if __name__ == "__main__":
    table3()
    table2b()
