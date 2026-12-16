"""Does the engine's greedy attain the MAXIMUM one-to-one matching?

Case A: no token conflicts (min_lag >= 1 -> every B starts strictly after A's end).
        Instance is convex bipartite; Glover (1967) says EDF greedy is maximum.
Case B: token conflicts allowed (min_lag = 0), which punches holes in each
        A's interval and breaks convexity.
"""
import random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tpattern.ci import _match_obs

def max_matching(a_ends, a_tok, b_starts, b_tok, d1, d2):
    """Exact maximum bipartite matching by Hopcroft-Karp-style augmentation."""
    na, nb = len(a_ends), len(b_starts)
    adj = []
    for i in range(na):
        lo, hi = a_ends[i] + d1, a_ends[i] + d2
        adj.append([j for j in range(nb)
                    if lo <= b_starts[j] <= hi
                    and (b_starts[j] > a_ends[i] or a_tok[i].isdisjoint(b_tok[j]))])
    matchB = [-1] * nb
    def try_aug(i, seen):
        for j in adj[i]:
            if seen[j]: continue
            seen[j] = True
            if matchB[j] == -1 or try_aug(matchB[j], seen):
                matchB[j] = i
                return True
        return False
    return sum(try_aug(i, [False] * nb) for i in range(na))

def trial(rng, min_lag):
    na = rng.randint(1, 9); nb = rng.randint(1, 9)
    a_ends = sorted(rng.randint(0, 60) for _ in range(na))
    b_starts = sorted(rng.randint(0, 60) for _ in range(nb))
    # token sets: small overlapping pools so the distinct-token rule can bite
    a_tok = [frozenset(rng.sample(range(6), rng.randint(1, 2))) for _ in range(na)]
    b_tok = [frozenset(rng.sample(range(6), rng.randint(1, 2))) for _ in range(nb)]
    d1 = min_lag; d2 = d1 + rng.randint(1, 25)
    g = _match_obs(a_ends, a_tok, [None]*nb, b_starts, b_tok, d1, d2, False)
    m = max_matching(a_ends, a_tok, b_starts, b_tok, d1, d2)
    return g, m

for label, min_lag in (("A  no token conflicts (min_lag=1)", 1),
                       ("B  token conflicts possible (min_lag=0)", 0)):
    rng = random.Random(20261114)
    n = 200_000
    eq = lt = gt = 0
    worst = None
    for _ in range(n):
        g, m = trial(rng, min_lag)
        if g == m: eq += 1
        elif g < m:
            lt += 1
            if worst is None: worst = (g, m)
        else: gt += 1
    print(f"{label}: {n:,} random instances")
    print(f"   greedy == maximum : {eq:,}  ({100*eq/n:.4f}%)")
    print(f"   greedy <  maximum : {lt:,}" + (f"   first shortfall greedy={worst[0]} max={worst[1]}" if worst else ""))
    print(f"   greedy >  maximum : {gt:,}  (impossible; sanity check)")
    print()
