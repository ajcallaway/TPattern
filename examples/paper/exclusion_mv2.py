"""The frequent-event exclusion is a researcher degree of freedom Table 6 never
varies, yet Sections 3.1 and 3.3 silently use DIFFERENT regimes for it.
Detection only (no calibration), so this is fast where it is tractable."""
import json, sys, time, signal
sys.path.insert(0, '/Users/acallaway/Documents/Research/tpattern')
import tpattern
from tpattern import read_table, Config
from tpattern.detect import Engine

print("tpattern", tpattern.__version__, flush=True)
DATA = '/Users/acallaway/Documents/Research/tpattern/data'
GROUPS = {"DefRecovery": "worldcup_defensive_recovery.csv"}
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
                  open('/Users/acallaway/Documents/Research/tpattern/results/exclusion_defrec.json','w'), indent=2)
print("\ndone", flush=True)
