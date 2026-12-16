"""Count vs signature-matched strength on the real World Cup data (0.1.18).

Both statistics on IDENTICAL surrogates: genuine lag (min_lag=1), profile null,
B = 2000, alpha = .005, q = .05, seed 20260714 (the by_all.py regime).

Detection of the B surrogates is farmed out to worker processes, but the
surrogates are drawn in the main process from ONE np.random.default_rng(seed) in
the same order as calibrate(), and every surrogate is scored with
tpattern.significance's own _summarise_surrogate/_tally/_finalise, so the result
is calibrate()'s result, only faster. `--check` additionally runs the serial
calibrate() and asserts the two agree exactly (used on Goals).

Groups: Goals, NonGoals, DefRecovery (data/worldcup_*.csv) and Pooled (all goals
+ non-goals, shot codes recoded Shot_X_Q -> Shot_Q: the applied paper's
outcome-blind set, applied_worldcup_analysis_v4.py load_all/recode/
shot_outcome_blind).

Usage: strength_real.py <group> [--B 2000] [--jobs 10] [--check]
Writes results/strength_real_<group>_B<B>.json.
"""
import argparse, json, os, sys, time
from collections import defaultdict
from multiprocessing import Pool
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import numpy as np                                                   # noqa: E402
import tpattern                                                      # noqa: E402
from tpattern import read_table, Config, calibrate, Observation      # noqa: E402
from tpattern.detect import Engine                                   # noqa: E402
from tpattern.randomise import build_profiles, profile_surrogate     # noqa: E402
from tpattern.significance import (Calibrated, CalibrationResult, _strength,  # noqa: E402
                                   _summarise_surrogate, _tally, _finalise)

SEED = 20260714
DATA = ROOT / "data"
FILES = {"Goals": "worldcup_goals.csv", "NonGoals": "worldcup_nongoals.csv",
         "DefRecovery": "worldcup_defensive_recovery.csv"}


def _load(f):
    return read_table(DATA / f, obs_start="obs_start", obs_end="obs_end", time_unit="ms")


def shot_outcome_blind(e):          # verbatim from applied_worldcup_analysis_v4.py
    p = e.split("_")
    return f"Shot_{p[-1]}" if p[0] == "Shot" else e


def load(group):
    if group in FILES:
        return _load(FILES[group])
    obs = _load(FILES["Goals"]) + _load(FILES["NonGoals"])
    return [Observation(o.name, o.start, o.end,
                        sorted((t, shot_outcome_blind(e)) for t, e in o.events)) for o in obs]


_CFG = None


def _init(cfg):
    global _CFG
    _CFG = cfg


def _work(surr):
    pats = [p for p in Engine(surr, _CFG).detect() if p.level >= 1]
    return _summarise_surrogate(pats)


def pcalibrate(obs, config, *, B, alpha=.005, q_target=.05, seed=SEED, jobs=10,
               statistic="count"):
    """calibrate(null='profile') with surrogate detection in parallel."""
    real_pats = [p for p in Engine(obs, config).detect() if p.level >= 1]
    real = [Calibrated(pattern=p, level=p.level, N=p.N, ci=p.ci,
                       strength=_strength(p)) for p in real_pats]
    profiles = build_profiles(obs)
    rng = np.random.default_rng(seed)
    sig_N = {p.signature(): p.N for p in real_pats}
    sig_S = {c.pattern.signature(): c.strength for c in real}
    beat_count, beat_strength = defaultdict(int), defaultdict(int)
    surr_strengths, surrogate_counts = defaultdict(list), defaultdict(list)
    track = {c.level for c in real}

    def gen():
        for _ in range(B):
            yield profile_surrogate(obs, profiles, rng)

    with Pool(jobs, initializer=_init, initargs=(config,)) as pool:
        for summ in pool.imap(_work, gen(), chunksize=4):   # ordered: same tally order
            _tally(summ, sig_N, sig_S, beat_count, beat_strength,
                   surr_strengths, surrogate_counts, track)
    _finalise(real, beat_count, beat_strength, surr_strengths, B, alpha, statistic)
    return CalibrationResult(real=real, surrogate_counts=surrogate_counts, B=B,
                             alpha=alpha, q_target=q_target, null="profile",
                             n_observations=len(obs), statistic=statistic)


def summarise(res):
    out = {"detected": len(res.real),
           "m_by_level": {}, "count": {}, "strength": {}, "patterns": []}
    for lv in sorted({c.level for c in res.real}):
        out["m_by_level"][str(lv)] = sum(1 for c in res.real if c.level == lv)
    for stat in ("count", "strength"):
        out[stat] = {"n_bh": len(res.kept("fdr", statistic=stat)),
                     "n_by": len(res.kept("fdr_by", statistic=stat)),
                     "n_holm": len(res.kept("fwer", statistic=stat)),
                     "bh_by_level": {}, "by_by_level": {}, "holm_by_level": {}}
        for lv in out["m_by_level"]:
            g = [c for c in res.real if c.level == int(lv)]
            sfx = "_count" if stat == "count" else "_sigstrength"
            out[stat]["bh_by_level"][lv] = sum(getattr(c, "fdr_q" + sfx) <= res.q_target for c in g)
            out[stat]["by_by_level"][lv] = sum(getattr(c, "fdr_q_by" + sfx) <= res.q_target for c in g)
            out[stat]["holm_by_level"][lv] = sum(bool(getattr(c, "fwer_keep" + sfx)) for c in g)
    for c in sorted(res.real, key=lambda c: (c.level, c.p_emp_count, -c.N)):
        out["patterns"].append({
            "pattern": c.pattern.signature(), "level": c.level, "N": c.N,
            "ci": list(c.ci) if c.ci else None, "strength": c.strength,
            "p_count": c.p_emp_count, "q_bh_count": c.fdr_q_count,
            "q_by_count": c.fdr_q_by_count, "holm_count": c.fwer_keep_count,
            "p_strength": c.p_emp_sigstrength, "q_bh_strength": c.fdr_q_sigstrength,
            "q_by_strength": c.fdr_q_by_sigstrength, "holm_strength": c.fwer_keep_sigstrength,
            "p_emp_strength_pooled": c.p_emp_strength})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("group", choices=list(FILES) + ["Pooled"])
    ap.add_argument("--B", type=int, default=2000)
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    obs = load(a.group)
    cfg = Config(min_lag=1)
    t0 = time.time()
    res = pcalibrate(obs, cfg, B=a.B, jobs=a.jobs)
    el = time.time() - t0
    out = dict(group=a.group, n_seq=len(obs), B=a.B, min_lag=1, null="profile",
               alpha=.005, q_target=.05, seed=SEED, version=tpattern.__version__,
               elapsed_s=round(el, 1), **summarise(res))
    if a.check:
        t1 = time.time()
        ser = calibrate(obs, cfg, null="profile", B=a.B, alpha=.005, q_target=.05, seed=SEED)
        pa = {c.pattern.signature(): (c.p_emp_count, c.p_emp_sigstrength, c.p_emp_strength,
                                      c.fdr_q, c.fdr_q_by, c.fwer_keep) for c in res.real}
        se = {c.pattern.signature(): (c.p_emp_count, c.p_emp_sigstrength, c.p_emp_strength,
                                      c.fdr_q, c.fdr_q_by, c.fwer_keep) for c in ser.real}
        assert pa == se, "parallel != serial calibrate()"
        assert dict(res.surrogate_counts) == dict(ser.surrogate_counts)
        out["serial_check"] = f"identical to serial calibrate() ({time.time()-t1:.0f}s)"
        c = {x.pattern.signature(): x for x in ser.kept("fdr")}
        out["serial_default_kept_fdr"] = [
            dict(pattern=s, N=x.N, p_emp=x.p_emp, q_bh=x.fdr_q, q_by=x.fdr_q_by, holm=x.fwer_keep)
            for s, x in c.items()]
        out["serial_default_counts"] = dict(detected=len(ser.real), n_bh=len(ser.kept("fdr")),
                                            n_by=len(ser.kept("fdr_by")),
                                            n_holm=len(ser.kept("fwer")))
    p = ROOT / "results" / f"strength_real_{a.group}_B{a.B}.json"
    p.write_text(json.dumps(out, indent=1))
    print(a.group, "detected", out["detected"], "m", out["m_by_level"],
          "count", {k: out["count"][k] for k in ("n_bh", "n_by", "n_holm")},
          "strength", {k: out["strength"][k] for k in ("n_bh", "n_by", "n_holm")},
          f"{el/60:.1f} min", out.get("serial_check", ""), flush=True)


if __name__ == "__main__":
    main()
