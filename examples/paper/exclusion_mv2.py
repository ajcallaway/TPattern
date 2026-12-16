"""Table 6: the detected-pattern count under three frequent-event regimes.

The frequent-event exclusion is a researcher degree of freedom the settings grid
(Table 5) does not vary, yet Sections 3.1 and 3.3 use different regimes for it.
Detection only (no calibration). Pass group names to restrict the run; without
arguments all three groups are run (the non-goals no-exclusion cell at lag 0 takes
several minutes; each cell is capped at 30 min and recorded as a timeout).

Usage: exclusion_mv2.py [Goals] [NonGoals] [DefRecovery]
Writes results/exclusion_multiverse.json (all groups) or exclusion_<group>.json.
"""
import json, os, sys, time, signal
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import tpattern
from tpattern import read_table, Config
from tpattern.detect import Engine

print("tpattern", tpattern.__version__, flush=True)
DATA = f'{ROOT}/data'
ALL_GROUPS = {"Goals": "worldcup_goals.csv",
              "NonGoals": "worldcup_nongoals.csv",
              "DefRecovery": "worldcup_defensive_recovery.csv"}
wanted = [a for a in sys.argv[1:] if a in ALL_GROUPS] or list(ALL_GROUPS)
GROUPS = {g: ALL_GROUPS[g] for g in wanted}
OUT = (f'{ROOT}/results/exclusion_multiverse.json' if len(GROUPS) == 3
       else f'{ROOT}/results/exclusion_{"_".join(GROUPS)}.json')
os.makedirs(f'{ROOT}/results', exist_ok=True)
THEME_SET = ["Interception", "Pass_Complete_NoPressure"]
regimes = [
    ("advisor rule (freq_exclude=1.5)", dict(freq_exclude=1.5)),
    ("THEME goals/non-goals set",       dict(exclude_events=THEME_SET)),
    ("no exclusion",                    dict(exclude_events=[])),
]

class Timeout(Exception): pass
def _alarm(*_): raise Timeout()
signal.signal(signal.SIGALRM, _alarm)

out = []
print(f"\n{'group':<13}{'regime':<34}{'lag0':>8}{'lag1':>8}  excluded", flush=True)
for g in GROUPS:
    obs = read_table(f"{DATA}/{GROUPS[g]}", obs_start="obs_start",
                     obs_end="obs_end", time_unit="ms")
    for name, kw in regimes:
        row = {"group": g, "regime": name}
        for lag in (0, 1):
            signal.alarm(1800)            # 30 min per cell, then record and move on
            try:
                t0 = time.time()
                eng = Engine(obs, Config(min_lag=lag, **kw))
                pats = [p for p in eng.detect() if p.level >= 1]
                row[f"lag{lag}"] = len(pats)
                row[f"lag{lag}_s"] = round(time.time() - t0, 1)
                if lag == 0:
                    row["excluded"] = sorted(getattr(eng, "excluded", []) or [])
            except Timeout:
                row[f"lag{lag}"] = None
                row.setdefault("excluded", [])
            finally:
                signal.alarm(0)
        out.append(row)
        f0 = row['lag0'] if row['lag0'] is not None else 'timeout'
        f1 = row['lag1'] if row['lag1'] is not None else 'timeout'
        print(f"{g:<13}{name:<34}{str(f0):>8}{str(f1):>8}  "
              f"{','.join(row.get('excluded') or []) or '-'}", flush=True)
        json.dump({"version": tpattern.__version__, "rows": out},
                  open(OUT, 'w'), indent=2)
print("\ndone", flush=True)
