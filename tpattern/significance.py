"""
Surrogate-calibrated significance — the mathematically defensible keep/reject.
=============================================================================

The analytic critical-interval p-value is not trustworthy here (see
diagnostics.py: the data are strongly non-Poisson, and the detector selects the
best of many windows and pairs). So we do not threshold it directly. Instead we
calibrate every detected pattern against surrogate data run through the
*identical* detection pipeline. Because the surrogate detection performs the same
window/pair selection, the comparison is automatically corrected for selection
bias; because the surrogate preserves each event type's real marginal structure
(profile-preserving null), it is also corrected for the wrong independence
assumption.

Per Andy's decision we compute TWO statistics side by side:

1. Signature-matched empirical p (primary, interpretable). For each real pattern,
   how often does the *same* pattern (identical signature) arise in the
   surrogates with an occurrence count at least as high?
       p_emp = (1 + #surrogates with that signature at N >= observed) / (1 + B)
   This asks, directly, "could chance have produced THIS pattern this strongly?"
   The +1/+1 is the standard Monte-Carlo correction (never reports p = 0).

2. Analytic strength (secondary). s = -log10(best-window binomial p), calibrated
   the same way against the pooled surrogate strength distribution. Reported for
   comparison / robustness, not as the primary decision.

Since 0.1.18 a third, optional statistic is available, selected with
``calibrate(statistic="strength")``: the *signature-matched strength*. It uses the
same surrogates and the same re-search, but a surrogate beats a real pattern when
its own detected pattern of the same signature reaches at least the real
pattern's analytic strength (rather than its occurrence count). Both
signature-matched statistics are computed in every run, on identical surrogates,
and stored on each ``Calibrated``; ``statistic`` only chooses which one drives
``p_emp``/``fdr_q``/``fdr_q_by``/``fwer_keep`` and ``kept()``. The default,
``"count"``, is unchanged from 0.1.17. See ``calibrate`` for the null each tests.

Two error-rate controls, both stratified by pattern level (the search space, and
hence the null, differs by level):

* FWER (family-wise) — a real pattern is kept only if its empirical p survives a
  Holm–Bonferroni step-down at level alpha across the patterns of its level.
  Controls P(any false pattern) <= alpha. Conservative; confirmatory.
* FDR (false discovery rate) — Benjamini–Hochberg on the empirical p-values at
  q_target. Controls the expected proportion of false patterns; more powerful,
  for screening.
"""

from __future__ import annotations

import math
import random
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .detect import Config, Engine
from .randomise import collapse_points, build_profiles, profile_surrogate, randomise_sample
from .pattern import Pattern


def _strength(p: Pattern) -> float:
    pv = p.p_value if p.p_value and p.p_value > 0 else 1e-300
    return -math.log10(pv)


STATISTICS = ("count", "strength")


@dataclass
class Calibrated:
    pattern: Pattern
    level: int
    N: int
    ci: tuple
    # The four decision fields below hold the values of the statistic selected in
    # calibrate(statistic=...); with the default "count" they are exactly the
    # pre-0.1.18 values.
    p_emp: float = 1.0        # signature-matched empirical p (selected statistic)
    strength: float = 0.0     # analytic -log10(p) of the real pattern
    p_emp_strength: float = 1.0   # empirical p of the analytic strength, POOLED per level (descriptive)
    fwer_keep: bool = False   # Holm on p_emp
    fdr_q: float = 1.0        # Benjamini-Hochberg q on p_emp
    fdr_q_by: float = 1.0     # Benjamini-Yekutieli q (dependence-robust FDR)
    # Both signature-matched statistics, always computed on the same surrogates
    # (0.1.18). *_count is the occurrence-count statistic (the default);
    # *_sigstrength is the signature-matched strength statistic.
    p_emp_count: float = 1.0
    fdr_q_count: float = 1.0
    fdr_q_by_count: float = 1.0
    fwer_keep_count: bool = False
    p_emp_sigstrength: float = 1.0
    fdr_q_sigstrength: float = 1.0
    fdr_q_by_sigstrength: float = 1.0
    fwer_keep_sigstrength: bool = False


@dataclass
class CalibrationResult:
    real: list[Calibrated]
    surrogate_counts: dict     # level -> list of per-surrogate pattern counts
    B: int
    alpha: float
    q_target: float
    null: str
    n_observations: int = 0    # sample size, so bout support can be reported
    statistic: str = "count"   # which signature-matched statistic drives p_emp/kept()
    seed: int | None = None    # the random seed the surrogates were drawn with

    def kept(self, method: str = "fdr", statistic: str | None = None) -> list[Calibrated]:
        """Surviving patterns under `method` ("fdr", "fdr_by"/"by", "fwer").

        `statistic` (None, "count" or "strength") selects the surrogate statistic;
        None uses the one the result was calibrated with (``self.statistic``).
        Both are always available because both are computed on the same surrogates.
        """
        stat = self.statistic if statistic is None else statistic
        if stat not in STATISTICS:
            raise ValueError(f"unknown statistic {stat!r}; expected one of {STATISTICS}")
        sfx = "_count" if stat == "count" else "_sigstrength"

        def field(c, base):
            # A result saved before 0.1.18 carries only the undecorated fields
            # (fdr_q, fdr_q_by, fwer_keep); its decision statistic was the count.
            # Pickle restores __dict__ alone, so the per-statistic names would
            # otherwise read the dataclass defaults and keep nothing.
            if base + sfx in c.__dict__:
                return getattr(c, base + sfx)
            return getattr(c, base)

        if method == "fwer":
            return [c for c in self.real if field(c, "fwer_keep")]
        if method in ("fdr_by", "by"):
            return [c for c in self.real if field(c, "fdr_q_by") <= self.q_target]
        return [c for c in self.real if field(c, "fdr_q") <= self.q_target]


def _benjamini_hochberg(items, get_p):
    """Assign BH q-values (in place ordering) to `items` by their p = get_p(x)."""
    m = len(items)
    if m == 0:
        return {}
    order = sorted(range(m), key=lambda i: get_p(items[i]))
    q = [0.0] * m
    running = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = get_p(items[i]) * m / (rank + 1)
        running = min(running, val)
        q[i] = min(1.0, running)
    return {id(items[i]): q[i] for i in range(m)}


def _benjamini_yekutieli(items, get_p):
    """Benjamini-Yekutieli q-values: the BH q scaled by the harmonic factor
    c(m) = sum_{i=1..m} 1/i, which gives false-discovery-rate control under
    arbitrary dependence among the p-values (Benjamini & Yekutieli, 2001).
    Surrogate p-values for patterns that share events are dependent, so this is
    the dependence-robust companion to the BH q; it is more conservative."""
    m = len(items)
    if m == 0:
        return {}
    cm = sum(1.0 / i for i in range(1, m + 1))
    bh = _benjamini_hochberg(items, get_p)
    return {k: min(1.0, v * cm) for k, v in bh.items()}


def _holm_keep(items, get_p, alpha):
    """Holm–Bonferroni step-down; return set of ids kept at family alpha."""
    m = len(items)
    order = sorted(range(m), key=lambda i: get_p(items[i]))
    kept = set()
    for rank, i in enumerate(order):
        if get_p(items[i]) <= alpha / (m - rank):
            kept.add(id(items[i]))
        else:
            break
    return kept


def calibrate(observations, config: Config | None = None, *,
              null: str = "profile", B: int = 200, alpha: float = 0.005,
              q_target: float = 0.05, seed: int = 20260714,
              statistic: str = "count") -> CalibrationResult:
    """Detect T-patterns, then test each one against a surrogate null.

    This is the main analysis call: it runs the detection for you and calibrates
    every detected pattern, so you do not need to call Engine.detect() first.

    Parameters
    ----------
    observations : list[Observation]
        The sample, e.g. from read_table().
    config : Config, optional
        Detection settings (defaults match THEME). Use Config(min_lag=1) to require
        a genuine temporal lag on frame-coded data. See advisor.recommend() for a
        data-driven suggestion.
    null : {"profile", "rotation", "shuffle"}
        The surrogate null. "profile" preserves each event type's marginal timing and
        destroys only cross-type coupling (recommended where timing is structured);
        "rotation"/"shuffle" are THEME-style nulls.
    B : int
        Number of surrogate datasets. The empirical p-value cannot fall below
        1/(B+1), so family-wise (FWER) claims need B > m/alpha (m = patterns tested,
        typically thousands). For false-discovery control the worst case is B > m/q for a
        family of m patterns, so B=200 screens a small family but not a large one:
        on the World Cup goals group (m=12, q=.05) it leaves the headline motif at
        q=.0597. Impact: too small silently caps
        significance — a genuine pattern cannot clear the correction floor; larger B
        gives a finer p at a runtime cost linear in B.
    alpha, q_target : float
        Family-wise level (Holm) and false-discovery target (Benjamini-Hochberg).
        Impact: lower q_target → fewer, safer FDR survivors; lower alpha → very few
        confirmatory FWER patterns (raise alpha to 0.05 for the conventional bar).
        FDR flags more (a few flukes) and is for screening; FWER flags fewer, very
        safely, and is for a single confirmatory claim.
    seed : int
        Fixes the surrogate draw, so results are reproducible.
    statistic : {"count", "strength"}
        The surrogate statistic that drives the decision (``p_emp``, ``fdr_q``,
        ``fdr_q_by``, ``fwer_keep`` and ``kept()``). In both, every surrogate is run
        through the full detector, so the critical-interval search is repeated in
        every surrogate exactly as on the real data; the two differ only in what
        is compared once the surrogate has found its own best pattern of the same
        signature (same event types, same tree):

        * ``"count"`` (default; unchanged since before 0.1.18) tests the null that
          *this signature recurs at least this often at some interval reaching
          significance, with the interval search repeated in every surrogate*. A
          surrogate beats the real pattern when its same-signature pattern has
          occurrence count N >= the real N.
        * ``"strength"`` tests the same null with the same search, compared on the
          *strength of the best interval*: a surrogate beats the real pattern when
          its same-signature pattern has analytic strength -log10(critical-interval
          p) >= the real pattern's strength (the maximum over same-signature
          patterns in that surrogate). Because strength accounts for the interval
          width and the event rates as well as N, it can separate a tight,
          moderately frequent coupling from a wide, frequent one that the count
          cannot.

        In both, a signature absent from a surrogate scores 0 and cannot beat the
        real pattern; empirical p = (1 + beats) / (B + 1); Benjamini-Hochberg,
        Benjamini-Yekutieli and Holm are applied per level as for the count. Both
        statistics are always computed, on identical surrogates, and stored on each
        result as ``p_emp_count``/``fdr_q_count``/``fdr_q_by_count``/
        ``fwer_keep_count`` and ``p_emp_sigstrength``/``fdr_q_sigstrength``/
        ``fdr_q_by_sigstrength``/``fwer_keep_sigstrength``, so they can be compared
        directly (``kept(method, statistic=...)``). Choose the statistic before
        looking at the results; picking whichever gives more survivors is a
        researcher degree of freedom.

        A *fixed-interval re-count* (scoring each surrogate at the critical
        interval found on the real data) is deliberately NOT offered: it conditions
        on an interval chosen on the observed data and then scores that interval
        on the data's own surrogates without repeating the choice, so the
        selection is not corrected for. In preliminary null analyses (B = 200) it
        admitted a pattern in 20 of 20 null datasets.

    Returns
    -------
    CalibrationResult
        Call .kept("fdr") or .kept("fwer") for the surviving patterns; each carries
        an empirical p (.p_emp) and q-value (.fdr_q).

    Raises
    ------
    ValueError
        If `statistic` is not "count" or "strength".
    """
    if statistic not in STATISTICS:
        raise ValueError(f"unknown statistic {statistic!r}; expected one of {STATISTICS}")
    config = config or Config()

    real_pats = [p for p in Engine(observations, config).detect() if p.level >= 1]
    real = [Calibrated(pattern=p, level=p.level, N=p.N, ci=p.ci,
                       strength=_strength(p)) for p in real_pats]

    profiles = build_profiles(observations) if null == "profile" else None
    np_rng = np.random.default_rng(seed)
    # rotation / shuffle act on the point set the detector sees (see collapse_points);
    # the profile null keeps drawing from the records as read, so that every number
    # published under it reproduces (its docstring states the consequence).
    base = collapse_points(observations) if config.collapse_duplicates else observations

    # signature-matched: per real signature, how many surrogates reach its N
    sig_N = {p.signature(): p.N for p in real_pats}
    beat_count: dict[str, int] = defaultdict(int)          # count-based
    sig_S = {c.pattern.signature(): c.strength for c in real}
    beat_strength: dict[str, int] = defaultdict(int)       # signature-matched strength
    # analytic-strength: pooled surrogate strengths per level for empirical p
    surr_strengths: dict[int, list[float]] = defaultdict(list)
    surrogate_counts: dict[int, list[int]] = defaultdict(list)
    track_levels = {c.level for c in real}

    # Monte-Carlo core: generate B surrogate datasets and run the *identical*
    # detector on each. Because detection performs the same window/pair selection
    # on the surrogates as on the real data, comparing counts is automatically
    # corrected for the detector's selection bias.
    for b in range(B):
        if null == "profile":
            surr = profile_surrogate(observations, profiles, np_rng)
        else:
            surr = randomise_sample(base, null, random.Random(seed + b))
        pats = [p for p in Engine(surr, config).detect() if p.level >= 1]
        _tally(_summarise_surrogate(pats), sig_N, sig_S, beat_count, beat_strength,
               surr_strengths, surrogate_counts, track_levels)

    _finalise(real, beat_count, beat_strength, surr_strengths, B, alpha, statistic)

    return CalibrationResult(real=real, surrogate_counts=surrogate_counts,
                             B=B, alpha=alpha, q_target=q_target, null=null,
                             n_observations=len(observations), statistic=statistic,
                             seed=seed)


def _summarise_surrogate(pats):
    """For one surrogate's detected patterns: the largest occurrence count and the
    largest analytic strength reached by each signature, and the strengths per
    level. (Separate from the tally so a caller can farm detection out to worker
    processes and still score with exactly this code.)"""
    best_by_sig: dict[str, int] = {}
    best_S_by_sig: dict[str, float] = {}
    per_level_strength: dict[int, list[float]] = defaultdict(list)
    for p in pats:
        sig = p.signature()
        if p.N > best_by_sig.get(sig, 0):
            best_by_sig[sig] = p.N
        st = _strength(p)
        if sig not in best_S_by_sig or st > best_S_by_sig[sig]:
            best_S_by_sig[sig] = st
        per_level_strength[p.level].append(st)
    return best_by_sig, best_S_by_sig, dict(per_level_strength)


def _tally(summary, sig_N, sig_S, beat_count, beat_strength, surr_strengths,
           surrogate_counts, track_levels):
    """Add one surrogate's summary to the running beat tallies, in place."""
    best_by_sig, best_S_by_sig, per_level_strength = summary
    # A surrogate "beats" a real pattern when the *same* signature occurs in it
    # at least as often as in the real data — i.e. chance reproduced it this
    # strongly. Tally those hits per signature across all B surrogates.
    for sig, n_obs in sig_N.items():
        if best_by_sig.get(sig, 0) >= n_obs:
            beat_count[sig] += 1
        # Same, compared on the strength of the surrogate's best interval for
        # this signature (absent signature = 0, cannot beat).
        if sig in best_S_by_sig and best_S_by_sig[sig] >= sig_S[sig]:
            beat_strength[sig] += 1
    # Also pool the surrogate strengths per level, and record how many patterns
    # this surrogate produced at each level (used for the analytic-strength p
    # and for the reported surrogate-count distribution).
    for lv in track_levels:
        surr_strengths[lv].extend(per_level_strength.get(lv, []))
        surrogate_counts[lv].append(len(per_level_strength.get(lv, [])))


def _finalise(real, beat_count, beat_strength, surr_strengths, B, alpha, statistic):
    """Empirical p-values and per-level corrections for both statistics, in place."""
    # empirical p-values (Monte-Carlo, +1/+1 correction)
    for c in real:
        sig = c.pattern.signature()
        c.p_emp_count = (1 + beat_count.get(sig, 0)) / (1 + B)
        c.p_emp_sigstrength = (1 + beat_strength.get(sig, 0)) / (1 + B)
        pool = surr_strengths.get(c.level, [])
        ge = sum(1 for s in pool if s >= c.strength)
        c.p_emp_strength = (1 + ge) / (1 + len(pool)) if pool else 1.0 / (1 + B)

    # per-level FWER (Holm) and FDR (BH, BY), separately for each statistic
    for lv in {c.level for c in real}:
        grp = [c for c in real if c.level == lv]
        for sfx in ("_count", "_sigstrength"):
            get = (lambda c, a="p_emp" + sfx: getattr(c, a))
            keep = _holm_keep(grp, get, alpha)
            qmap = _benjamini_hochberg(grp, get)
            bymap = _benjamini_yekutieli(grp, get)
            for c in grp:
                setattr(c, "fwer_keep" + sfx, id(c) in keep)
                setattr(c, "fdr_q" + sfx, qmap[id(c)])
                setattr(c, "fdr_q_by" + sfx, bymap[id(c)])

    # the selected statistic drives the decision fields
    sfx = "_count" if statistic == "count" else "_sigstrength"
    for c in real:
        c.p_emp = getattr(c, "p_emp" + sfx)
        c.fdr_q = getattr(c, "fdr_q" + sfx)
        c.fdr_q_by = getattr(c, "fdr_q_by" + sfx)
        c.fwer_keep = getattr(c, "fwer_keep" + sfx)


# ---- comparing nulls ---------------------------------------------------------

@dataclass
class NullComparison:
    """Calibration of one sample under several surrogate nulls, and their difference.

    The informative output is the DIFFERENCE between nulls, not either null alone.
    The surviving sets need not nest (a pattern can clear one null and not the other
    in either direction); with the profile and rotation nulls they split into:

      * the *core*  -- patterns surviving under every null: the coupling (sequence)
        claim, genuine coordination beyond each event type's own timing;
      * the *shell* -- patterns surviving the rotation null but not the profile null:
        co-occurrence driven by shared timing (two types that inhabit the same phase
        of play) rather than by coordination.

    The shell is a finding in its own right, not noise: it answers "which actions
    occupy the same moment?" while the core answers "which actions are chained?".
    Build one with compare_nulls().
    """
    nulls: list
    method: str
    q_target: float
    results: dict            # null -> CalibrationResult
    detected: dict           # null -> {signature: Calibrated} (detection is null-independent)
    survives: dict           # null -> set(signature) surviving the correction
    common: set              # signatures surviving under ALL nulls (the core)
    unique: dict             # null -> set(signature) surviving under that null alone

    def _q(self, null, sig):
        c = self.detected[null].get(sig)
        return None if c is None else c.fdr_q

    def _N(self, sig):
        for d in self.detected.values():
            if sig in d:
                return d[sig].N
        return None

    def layer(self, sig):
        """Which layer a surviving pattern occupies: 'core', '<null>-only', or a join."""
        surv = tuple(n for n in self.nulls if sig in self.survives[n])
        if len(surv) == len(self.nulls):
            return "core"
        if len(surv) == 1:
            return f"{surv[0]}-only"
        return "+".join(surv) if surv else "none"

    def rows(self):
        """One row per pattern surviving under at least one null, most significant first.

        Each row: signature, N, layer, and per-null (survives, q). Tidy for a table.
        """
        anysurv = set().union(*self.survives.values()) if self.survives else set()
        sigs = sorted(anysurv, key=lambda s: min((self._q(n, s) or 1.0) for n in self.nulls))
        return [{
            "signature": s,
            "N": self._N(s),
            "layer": self.layer(s),
            "survives": {n: (s in self.survives[n]) for n in self.nulls},
            "q": {n: self._q(n, s) for n in self.nulls},
        } for s in sigs]

    def summary(self):
        """Short text summary that leads with the difference between nulls."""
        pr = set(self.nulls) >= {"profile", "rotation"}
        alpha = next(iter(self.results.values())).alpha if self.results else None
        crit = (f"Holm alpha={alpha}" if self.method == "fwer"
                else f"{self.method.upper()} q<={self.q_target}")
        lines = [f"{n:10s}: {len(self.survives[n])} survive ({crit})" for n in self.nulls]
        lines.append(f"core (survives all{', the coupling claim' if pr else ''}): {len(self.common)}")
        for n in self.nulls:
            if self.unique[n]:
                tag = " (shared-timing shell)" if (n == "rotation" and "profile" in self.nulls) else ""
                lines.append(f"{n}-only{tag}: {len(self.unique[n])}")
        return "\n".join(lines)

    def __str__(self):
        head = f"Null comparison [{', '.join(self.nulls)}]"
        tab = [f"  {'pattern':<50s} {'N':>4s}  "
               + "  ".join(f"{n[:8]:>9s}" for n in self.nulls) + "  layer"]
        for r in self.rows():
            cells = "  ".join(
                ((f"{r['q'][n]:.3f}" if r['q'][n] is not None else "  -  ")
                 + ("*" if r['survives'][n] else " ")).rjust(9)
                for n in self.nulls)
            tab.append(f"  {r['signature'][:50]:<50s} {r['N']:>4d}  {cells}  {r['layer']}")
        return (head + "\n" + self.summary() + "\n\n" + "\n".join(tab)
                + "\n  (* = survives the correction; q shown per null)")


def compare_nulls(observations, config=None, *, nulls=("profile", "rotation"),
                  B=200, alpha=0.005, q_target=0.05, method="fdr", seed=20260714,
                  statistic="count"):
    """Calibrate one sample under several nulls and decompose the survivors.

    This is the 'both' option: it runs calibrate() once per null and reports, for
    every pattern, which nulls it survives under, so the DIFFERENCE between nulls is
    explicit. With the default profile-vs-rotation pair the result splits into a
    coupling core (survives both) and a shared-timing shell (rotation-only); the
    shell is a positive finding, not noise (see NullComparison).

    Parameters mirror calibrate(); `nulls` is the tuple of nulls to compare and
    `method` selects "fdr" or "fwer" for deciding survival, and `statistic`
    ("count" default, or "strength") the surrogate statistic, as in calibrate(). Detection is identical
    across nulls, so only the calibration is repeated.

    Returns a NullComparison: print it for a table, or use .rows()/.common/.unique.
    """
    config = config or Config()
    nulls = list(nulls)
    results = {n: calibrate(observations, config, null=n, B=B, alpha=alpha,
                            q_target=q_target, seed=seed, statistic=statistic)
               for n in nulls}
    detected = {n: {c.pattern.signature(): c for c in results[n].real} for n in nulls}
    survives = {n: {c.pattern.signature() for c in results[n].kept(method)} for n in nulls}
    common = set.intersection(*survives.values()) if survives else set()
    unique = {n: survives[n] - set().union(*[survives[m] for m in nulls if m != n])
              for n in nulls}
    return NullComparison(nulls=nulls, method=method, q_target=q_target,
                          results=results, detected=detected, survives=survives,
                          common=common, unique=unique)
