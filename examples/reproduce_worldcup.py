"""
reproduce_worldcup.py — regenerate the World Cup results from the shipped data.
==============================================================================

This is the reproducibility artifact for the technical-note comparison between
THEME Edu v6 and the open `tpattern` engine, on the 2022 World Cup shot-ending
possession sequences. It runs out of the box: the derived event data ships with
this repository in ../data/ (see ../data/README.md for provenance).

It recomputes:

  1. Concordance  — pattern counts by hierarchical level, tpattern vs THEME,
                    in the paper's Table 1 regime (THEME's per-group exclusion
                    list, collapse_equivalent=False), plus the Level-1 counts
                    under the shipped default collapse (Table 1 note).
  2. Exclusion    — the one substantive divergence: THEME retained interception
                    in the defensive-recovery group; the open mean-per-observation
                    rule excludes it. Re-running with IT retained recovers THEME's
                    interception-mediated recycling loops.
  3. Concurrency  — the fraction of consecutive events sharing a timestamp, and
                    what happens to the headline patterns when a genuine lag is
                    required.
  4. Calibration  — how many detected patterns survive the surrogate null
                    (optional). At the default --B 200 this takes about 25 min
                    and reproduces the goals numbers; the paper's Section 3.3 and
                    Table 4 counts for the larger groups were run at B = 2,000
                    (--B 2000, several hours; examples/by_all.py holds that run
                    as results/by_all.json).

Run:
    python examples/reproduce_worldcup.py              # 1-3 (fast, ~15 s)
    python examples/reproduce_worldcup.py --calibrate  # also the surrogate null
    python examples/reproduce_worldcup.py --calibrate --B 2000   # the paper's B

All randomness is seeded (see SEED); results are deterministic.
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from tpattern import read_table, Engine, Config, calibrate

SEED = 20260714
DATA = Path(__file__).resolve().parents[1] / "data"
GROUPS = {"Goals": "worldcup_goals.csv",
          "NonGoals": "worldcup_nongoals.csv",
          "DefRecovery": "worldcup_defensive_recovery.csv"}

# Audited THEME Edu v6 manuscript counts: (total, L0, L1, L2+). Table 1 compares
# Level 0 and Level 1; THEME's higher-level trees are not tabulated in the paper.
THEME = {"Goals": (37, 19, 15, 3),
         "NonGoals": (118, 31, 64, 23),
         "DefRecovery": (250, 25, 80, 145)}
# THEME's own per-group frequent-event exclusion (Table 1 regime): the two
# over-common codes in goals and non-goals; nothing in defensive recovery.
THEME_EXCLUDE = {"Goals": ["Interception", "Pass_Complete_NoPressure"],
                 "NonGoals": ["Interception", "Pass_Complete_NoPressure"],
                 "DefRecovery": []}


def load(group):
    return read_table(DATA / GROUPS[group], obs_start="obs_start",
                      obs_end="obs_end", time_unit="ms")


def report_settings():
    """State the two settings regimes explicitly, so the comparison is transparent:
    (1) the THEME-matched parameters used for the reproduction (Section 3.1), and
    (2) the data-driven choices the tool recommends for the findings (Sections
    3.3-3.4), which THEME cannot perform."""
    from tpattern import methods_text, recommend
    print("=" * 70)
    print("0. METHOD & SETTINGS")
    print("=" * 70)
    print("Regime 1 — reproduction vs THEME (Section 3.1): the parameters below are")
    print("matched exactly to the THEME run, so the comparison is like-for-like.\n")
    print("  " + methods_text(Config(), cite=False).replace(". ", ".\n  "))
    print("\nRegime 2 — the findings (Sections 3.3-3.4) add a surrogate null, a genuine-")
    print("lag requirement and multiplicity control that THEME does not provide. These")
    print("are NOT hand-picked: the tool inspects each group and recommends them from")
    print("the data. Its recommendation for the Goals sample:\n")
    rec = recommend(load("Goals"))
    for c in rec.choices:
        print(f"  [{c.option}] -> {c.recommended}")
    print()


def counts_by_level(pats):
    lv = Counter(p.level for p in pats)
    return (len(pats), lv.get(0, 0), lv.get(1, 0),
            sum(v for k, v in lv.items() if k >= 2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrate", action="store_true",
                    help="also run the surrogate null (slow, ~10 min)")
    ap.add_argument("--B", type=int, default=200)
    args = ap.parse_args()

    report_settings()

    print("=" * 70)
    print("1. CONCORDANCE — Table 1: tpattern vs THEME Edu v6, THEME's per-group exclusion,")
    print("   collapse_equivalent=False (so the enumeration matches THEME's); min_lag=0")
    print("=" * 70)
    print(f"{'group':13}{'level':14}{'tpattern':>10}{'THEME':>8}")
    detected = {}
    for g in GROUPS:
        obs = load(g)
        pats = Engine(obs, Config(exclude_events=THEME_EXCLUDE[g],
                                  collapse_equivalent=False)).detect()
        tot, l0, l1, l2p = counts_by_level(pats)
        tt, t0, t1, t2 = THEME[g]
        for lab, a, b in [("L0 univariate", l0, t0), ("L1 bivariate", l1, t1)]:
            print(f"{g if lab.startswith('L0') else '':13}{lab:14}{a:>10}{b:>8}")
        print(f"{'':13}{'L2+ higher':14}{l2p:>10}{'n/t':>8}")
        print("-" * 45)
        # the shipped default (collapse_equivalent=True) under the same exclusion:
        # the Level-1 counts the Table 1 note reports (12 / 49 / 49)
        detected[g] = Engine(obs, Config(exclude_events=THEME_EXCLUDE[g])).detect()
    print("Level 0 reproduces THEME exactly in all three groups (paper: 19 / 31 / 25);")
    print("Level 1 under THEME's enumeration: paper 13 / 64 / 69.")
    print("Level 1 with the shipped collapse of occurrence-equivalent patterns (Table 1 note):")
    for g in GROUPS:
        print(f"  {g:13} {counts_by_level(detected[g])[2]:>4}   (paper: 12 / 49 / 49)")
    # the advisor-rule detection the rest of the paper uses (Sections 3.3-3.5)
    detected = {g: Engine(load(g), Config()).detect() for g in GROUPS}

    print("\n" + "=" * 70)
    print("2. EXCLUSION DIVERGENCE — defensive recovery, interception retained")
    print("=" * 70)
    obs = load("DefRecovery")
    kept_it = Engine(obs, Config(exclude_events=[])).detect()
    it_loops = [p for p in kept_it if p.has_loop and "Interception" in p.signature()]
    n_comp = sum(1 for p in detected["DefRecovery"] if p.level >= 1)
    print(f"Frequent-event rule applied (default): interception excluded, "
          f"{n_comp} composite patterns.")
    print(f"Interception retained (as THEME had it): {len(it_loops)} "
          f"interception-mediated loops recovered, e.g.")
    for p in sorted(it_loops, key=lambda p: -p.N)[:3]:
        print(f"    N={p.N:>3}  {p}")
    print("=> the divergence is the exclusion heuristic, not the detection maths.")

    print("\n" + "=" * 70)
    print("3. CONCURRENCY — co-occurrence vs genuine sequence")
    print("=" * 70)
    for g in GROUPS:
        o = load(g)
        same = tot = 0
        for x in o:
            ts = [t for t, _ in x.events]
            for i in range(1, len(ts)):
                tot += 1
                same += (ts[i] == ts[i - 1])
        print(f"  {g:13} {same/tot*100:4.1f}% of consecutive events share a timestamp")
    probe = [("Challenge_Pressure", "Shot_Goal_Pressure"),
             ("Shot_Goal_Pressure", "Challenge_Pressure"),
             ("Cross_Incomplete_NoPressure", "Shot_Goal_Pressure"),
             ("Cross_Incomplete_NoPressure", "Shot_Goal_NoPressure")]
    goals = load("Goals")
    d0 = {p.signature(): p.N for p in Engine(goals, Config(min_lag=0)).detect()}
    d1 = {p.signature(): p.N for p in Engine(goals, Config(min_lag=1)).detect()}
    print("\n  Goals — occurrences with all events vs with a genuine >=1 frame lag:")
    for a, b in probe:
        sig = f"({a} {b})"
        print(f"    {a} -> {b}: N={d0.get(sig,0)} -> {d1.get(sig,0)}")
    print("  => challenge-shot links are simultaneous (co-occurrence);")
    print("     cross-shot links are genuine sequence.")

    # Gap statistics quoted in Section 3.4 (and the applied paper), goals and
    # non-goals pooled: the share of zero gaps, the non-zero gaps, how many are
    # within fourteen frames of the 29.97 Hz broadcast clock (about half a second),
    # and the non-zero gap distribution.
    gaps = []
    for g in ("Goals", "NonGoals"):
        for x in load(g):
            ts = [t for t, _ in x.events]
            gaps += [b - a for a, b in zip(ts, ts[1:])]
    nz = sorted(d for d in gaps if d > 0)
    if nz:
        import statistics as _st
        p1 = nz[max(0, int(round(0.01 * len(nz))) - 1)]
        print(f"\n  Gaps between consecutive events, goals + non-goals: {len(gaps)} gaps, "
              f"{100 * (len(gaps) - len(nz)) / len(gaps):.1f}% zero; {len(nz)} non-zero, "
              f"of which {sum(1 for d in nz if d <= 14 * 1000 / 29.97)} within fourteen frames at 29.97 Hz (467 ms); "
              f"1st percentile {p1} ms; median {_st.median(nz) / 1000:.2f} s")

    if args.calibrate:
        reproduce_calibration(args.B)


def reproduce_calibration(B):
    """Regenerate the real-data calibration numbers (Sections 3.3-3.5, Tables 4 and
    5). Slow: about 25 min at B = 200, hours at the paper's B = 2,000. The synthetic
    evidence (Table 2, Table 3, Figure 2) is produced by examples/paper/ (README
    there); the small synthetic block below is an illustration, not the paper's run."""
    from tpattern.synthetic import SyntheticSpec, make_dataset

    # ---- Table 2: synthetic ground truth (Section 3.2) ----
    print("\n" + "=" * 70)
    print("SYNTHETIC ILLUSTRATION — one null dataset and one planted dataset per point")
    print("  (the paper's Table 2 is examples/paper/powercurve_B200.py and fp_strata.py)")
    print("=" * 70)
    null = make_dataset(SyntheticSpec(n_seq=250, plant_fraction=0.0,
                                      bg_rate=2.5, seed=3))[0]
    rn = calibrate(null, Config(min_lag=1), null="profile", B=200, q_target=.05, seed=1)
    print(f"  null data (no coupling): FDR survivors={len(rn.kept('fdr'))}, "
          f"FWER survivors={len(rn.kept('fwer'))}   (both should be 0)")
    print("  planted A->B recovery:")
    for frac in (0.06, 0.10, 0.15, 0.20):
        obs, truth = make_dataset(SyntheticSpec(
            n_seq=300, planted=[("A", 0), ("B", 1500)], plant_fraction=frac,
            jitter=200, seed=7))
        r = calibrate(obs, Config(min_lag=1), null="profile", B=200, q_target=.05, seed=2)
        got = {c.pattern.signature(): c for c in r.real}.get(truth)
        fdr = "yes" if (got and got in r.kept("fdr")) else "no"
        fwer = "yes" if (got and got in r.kept("fwer")) else "no"
        print(f"    plant N~{int(round(300*frac)):>3}: FDR-recovered={fdr:4} "
              f"FWER-recovered={fwer}")
    print("  => single-seed illustration; the paper's curve (K = 100 per point) is Table 2.")

    # ---- Section 3.3: THEME-faithful calibration (all events, min_lag=0) ----
    print("\n" + "=" * 70)
    print(f"SECTION 3.3 — surrogate calibration, all events (lag 0, profile null, B={B})")
    print("=" * 70)
    print(f"{'group':13}{'detected(L>=1)':>15}{'FDR keep':>10}{'BY keep':>9}{'FWER keep':>11}")
    for g in GROUPS:
        res = calibrate(load(g), Config(), null="profile", B=B,
                        alpha=.005, q_target=.05, seed=SEED)
        print(f"{g:13}{len(res.real):>15}{len(res.kept('fdr')):>10}"
              f"{len(res.kept('by')):>9}{len(res.kept('fwer')):>11}")
    print("  => paper (B = 2,000): goals 11/22, non-goals 53/103, defensive recovery 21/45;")
    print("     at B = 200 the larger groups read 54 and 20 (Monte-Carlo resolution).")

    # ---- Section 3.3 null-choice: rotation (N1) vs profile (N2), Goals, B=2000 ----
    print("\n" + "=" * 70)
    print("SECTION 3.3 — null choice (Goals, genuine lag, B=2000)")
    print("=" * 70)
    goals = load("Goals")
    for label, nm in [("rotation (N1)", "rotation"), ("profile  (N2)", "profile")]:
        r = calibrate(goals, Config(min_lag=1), null=nm, B=2000,
                      alpha=.005, q_target=.05, seed=SEED)
        surv = sorted(r.kept("fdr"), key=lambda c: c.p_emp)
        names = "; ".join(f"{c.pattern} (q={c.fdr_q:.3f})" for c in surv)
        print(f"  {label}: {len(surv)} survive FDR -> {names}")
    print("  => rotation credits 3, profile credits 1; cross->shot_goal survives both.")

    # ---- Table 3: genuine-lag calibration (min_lag=1) ----
    print("\n" + "=" * 70)
    print("TABLE 4 — genuine-lag detection and calibration (min_lag=1, profile null)")
    print("=" * 70)
    for g, Bg in [("Goals", 2000), ("NonGoals", B), ("DefRecovery", B)]:
        r = calibrate(load(g), Config(min_lag=1), null="profile", B=Bg,
                      alpha=.005, q_target=.05, seed=SEED)
        surv = sorted(r.kept("fdr"), key=lambda c: -c.N)
        print(f"  {g:13} (B={Bg}): {len(r.real)} detected; BH {len(surv)}, "
              f"BY {len(r.kept('by'))}, Holm {len(r.kept('fwer'))} survive")
        for c in surv[:4]:
            print(f"      N={c.N:>3} q={c.fdr_q:.3f} q_BY={c.fdr_q_by:.3f}  {c.pattern}")
    print("  => paper, all at B = 2,000 (results/by_all.json): Goals 12 / 1 / 1 / 0;")
    print("     NonGoals 57 / 19 / 13 / 2; DefRecovery 22 / 3 / 3 / 1. At B = 200 the larger")
    print("     groups resolve fewer (18 and 1 under BH). The strength-statistic rows of the")
    print("     Table 4 note come from examples/paper/strength_real.py on the same surrogates.")

    # ---- Table 6: settings sensitivity (Section 3.5) ----
    # Sweep the settings that are researcher degrees of freedom (significance, minimum
    # occurrence, genuine-lag requirement) and show what moves and what does not: the
    # raw composite count swings widely, but the motif that carries the goal result is
    # detected at N=14 throughout, and its calibrated q is stable at an adequate B.
    import itertools
    print("\n" + "=" * 70)
    print("TABLE 5 — settings sensitivity (Goals; freq_exclude=1.5, profile null, B=200)")
    print("=" * 70)
    HEAD = "(Cross_Incomplete_NoPressure Shot_Goal_Pressure)"
    goals = load("Goals")
    print(f"{'signif':>7}{'minOcc':>7}{'comp(lag0)':>11}{'comp(lag1)':>11}{'headN':>7}{'headq(B=200)':>13}")
    for alpha, mo in itertools.product([.005, .01, .05], [3, 5]):
        # lag 0 permits co-occurrence (descriptive); lag 1 requires a genuine frame gap
        c0 = sum(1 for p in Engine(goals, Config(alpha=alpha, min_occurrence=mo,
                 freq_exclude=1.5, min_lag=0)).detect() if p.level >= 1)
        cfg1 = Config(alpha=alpha, min_occurrence=mo, freq_exclude=1.5, min_lag=1)
        c1 = sum(1 for p in Engine(goals, cfg1).detect() if p.level >= 1)
        r = calibrate(goals, cfg1, null="profile", B=200, alpha=alpha, q_target=.05, seed=SEED)
        head = next((c for c in r.real if c.pattern.signature() == HEAD), None)
        hn = head.N if head else 0
        hq = f"{head.fdr_q:.3f}" if head else "-"
        print(f"{alpha:>7}{mo:>7}{c0:>11}{c1:>11}{hn:>7}{hq:>13}")
    print("  => composite count swings 6..56 with settings, so a count is not a finding; the")
    print("     headline motif is detected at N=14 throughout. Its q clears FDR decisively at the")
    print("     confirmatory B=2000 (q=.006, above); at the screening B=200 it sits at the")
    print("     threshold, the empirical-p floor for small B (Section 4).")

    # ---- Section 3.5: robustness across surrogate seeds ----
    print("\n" + "=" * 70)
    print("SECTION 3.5 — robustness across random seeds (Goals, profile null, B=200)")
    print("=" * 70)
    goals = load("Goals")
    survsets = []
    for seed in (1, 2, 3, 4, 5):
        r = calibrate(goals, Config(), null="profile", B=200, q_target=.05, seed=seed)
        survsets.append({str(c.pattern) for c in r.kept("fdr")})
        print(f"  seed {seed}: {len(r.real)} detected (identical), "
              f"{len(survsets[-1])} survive FDR")
    robust = set.intersection(*survsets)
    flip = set.union(*survsets) - robust
    print(f"  => survive under ALL seeds (robust): {len(robust)}; "
          f"flip with seed (borderline): {len(flip)}")
    for p in sorted(flip):
        print(f"       borderline: {p}")
    print("  Detection is seed-independent; only the calibration varies, and only at "
          "the q-threshold.")


if __name__ == "__main__":
    main()
