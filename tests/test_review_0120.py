"""Checks added at the 0.1.20 code review.

Each test pins a behaviour the manuscripts state about the package, against an
independent reference (scipy, brute force) or a concrete input, so that a wrong
formula or a regressed fix fails here in seconds rather than only through the
three-minute B = 2000 headline pin.
"""

import csv
import io
import contextlib
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
import scipy
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tpattern import (Config, Observation, read_table, DataFormatError, methods_text,   # noqa: E402
                      calibrate, run_analysis, report, new_analysis)
from tpattern.ci import binom_sf, _match_obs                                            # noqa: E402
from tpattern.significance import (_benjamini_hochberg, _benjamini_yekutieli,           # noqa: E402
                                   _holm_keep, compare_nulls)
from tpattern.randomise import rotate, shuffle, collapse_points                          # noqa: E402
from tpattern.detect import Engine                                                      # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "worldcup_goals.csv"
needs_data = pytest.mark.skipif(not DATA.exists(), reason="shipped data not present")


# ----------------------------------------------------------------- statistics
def test_binomial_tail_matches_scipy():
    rng = np.random.default_rng(0)
    for _ in range(500):
        n = int(rng.integers(1, 400))
        k = int(rng.integers(0, n + 2))
        p = float(rng.uniform(1e-6, 0.5))
        assert binom_sf(k, n, p) == pytest.approx(stats.binom.sf(k - 1, n, p), rel=1e-9, abs=1e-300)


class _P:
    def __init__(self, p):
        self.p = p


@pytest.mark.skipif(not hasattr(stats, "false_discovery_control"),
                    reason="scipy >= 1.11 needed for the reference implementation")
def test_bh_and_by_match_scipy_reference():
    rng = np.random.default_rng(1)
    for m in (1, 2, 5, 25):
        for _ in range(5):
            ps = rng.uniform(0, 1, m)
            ps[: m // 3] = 1 / 201                       # a block tied at the Monte-Carlo floor
            items = [_P(float(p)) for p in ps]
            bh = _benjamini_hochberg(items, lambda x: x.p)
            by = _benjamini_yekutieli(items, lambda x: x.p)
            ref_bh = stats.false_discovery_control(ps, method="bh")
            ref_by = stats.false_discovery_control(ps, method="by")
            for it, rb, ry in zip(items, ref_bh, ref_by):
                assert bh[id(it)] == pytest.approx(min(1.0, rb), rel=1e-12)
                assert by[id(it)] == pytest.approx(min(1.0, ry), rel=1e-12)


def test_floor_tie_q_is_p0_m_over_k():
    """Supplementary Note S2: k patterns tied at the floor p0 in a family of m get q = p0 m / k."""
    p0 = 1 / 201
    items = [_P(p0)] * 0 + [_P(p0) for _ in range(3)] + [_P(0.3), _P(0.5), _P(0.9), _P(0.95), _P(0.99), _P(1.0), _P(0.7)]
    q = _benjamini_hochberg(items, lambda x: x.p)
    for it in items[:3]:
        assert q[id(it)] == pytest.approx(p0 * 10 / 3)


def test_holm_step_down():
    items = [_P(0.001), _P(0.011), _P(0.03), _P(0.5)]
    kept = _holm_keep(items, lambda x: x.p, 0.05)
    # 0.001 <= .05/4, 0.011 <= .05/3, 0.03 > .05/2 stops the step-down
    assert kept == {id(items[0]), id(items[1])}
    assert _holm_keep([], lambda x: x.p, 0.05) == set()
    one = [_P(0.04)]
    assert _holm_keep(one, lambda x: x.p, 0.05) == {id(one[0])}


def test_greedy_matching_is_a_maximum_matching():
    """Supplementary Note S1: earliest-deadline greedy attains the maximum one-to-one matching."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import maximum_bipartite_matching
    rng = random.Random(5)
    for _ in range(300):
        na, nb = rng.randint(1, 12), rng.randint(1, 12)
        a_ends = sorted(rng.randint(0, 200) for _ in range(na))
        b_starts = sorted(rng.randint(0, 200) for _ in range(nb))
        d1 = rng.randint(0, 30); d2 = d1 + rng.randint(0, 60)
        a_tok = [frozenset((i,)) for i in range(na)]
        b_tok = [frozenset((100 + j,)) for j in range(nb)]
        greedy = _match_obs(a_ends, a_tok, b_starts, b_starts, b_tok, d1, d2, False)
        adj = np.zeros((na, nb), dtype=int)
        for i, ae in enumerate(a_ends):
            for j, bs in enumerate(b_starts):
                if ae + d1 <= bs <= ae + d2:
                    adj[i, j] = 1
        ref = int((maximum_bipartite_matching(csr_matrix(adj), perm_type="column") >= 0).sum()) if adj.any() else 0
        assert greedy == ref


# ----------------------------------------------------------------- surrogates
def _toy_obs():
    rng = random.Random(3)
    out = []
    for k in range(40):
        evs = []
        for _ in range(12):
            evs.append((rng.randint(0, 1000), rng.choice("ABCDE")))
        # force co-timed events and a repeated record
        evs.append((500, "A")); evs.append((500, "B")); evs.append((500, "A"))
        out.append(Observation(name=f"o{k}", start=0, end=1000, events=sorted(evs)))
    return out


def _points(obs_list):
    return sum(len({(ev, t) for t, ev in o.events}) for o in obs_list)


def test_rotation_and_shuffle_preserve_the_collapsed_point_set():
    base = collapse_points(_toy_obs())
    rng = random.Random(9)
    for fn in (rotate, shuffle):
        surr = [fn(o, rng) for o in base]
        for o, s in zip(base, surr):
            assert all(o.start <= t <= o.end for t, _ in s.events)
            if fn is shuffle:
                # no same-type clash remains, so the detector's collapse removes nothing
                assert len({(ev, t) for t, ev in s.events}) == len(o.events)
                assert sorted(ev for _, ev in s.events) == sorted(ev for _, ev in o.events)
                assert sorted(t for t, _ in s.events) == sorted(t for t, _ in o.events)
            else:
                from collections import Counter
                assert Counter(ev for _, ev in s.events) == Counter(ev for _, ev in o.events)


def test_shuffle_is_the_plain_permutation_when_nothing_is_co_timed():
    o = Observation(name="o", start=0, end=100, events=[(1, "A"), (5, "B"), (9, "C"), (20, "A")])
    r1, r2 = random.Random(3), random.Random(3)
    s = shuffle(o, r1)
    types = [ev for _, ev in o.events]; r2.shuffle(types)
    assert s.events == sorted(zip([t for t, _ in o.events], types))
    assert r1.random() == r2.random()          # identical stream consumption


def test_collapse_points_is_a_no_op_without_repeats():
    o = Observation(name="o", start=0, end=10, events=[(1, "A"), (1, "B"), (3, "A")])
    assert collapse_points([o])[0] is o


# ---------------------------------------------------------------- config / engine
def test_config_rejects_values_the_engine_would_misuse():
    for bad in (dict(alpha=0), dict(alpha=2), dict(min_occurrence=0), dict(min_lag=-1),
                dict(max_level=0), dict(freq_exclude_mode="sd"), dict(lumping_factor=1.5),
                dict(min_samples_frac=2)):
        with pytest.raises(ValueError):
            Config(**bad)


def test_lumping_factor_zero_is_off():
    obs = _toy_obs()
    a = Engine(obs, Config(min_lag=1, lumping_factor=None)).detect()
    b = Engine(obs, Config(min_lag=1, lumping_factor=0)).detect()
    assert [p.signature() for p in a] == [p.signature() for p in b]


# ---------------------------------------------------------------- methods text
def test_methods_text_states_the_rule_in_force_and_the_defaults():
    obs = _toy_obs()
    per = methods_text(Config(), observations=obs)
    sd = methods_text(Config(freq_exclude=2.5, freq_exclude_mode="theme_sd"), observations=obs)
    assert "mean number of occurrences per observation" in per
    assert "standard deviations" in sd and "per observation exceeded" not in sd
    assert "Under this rule" in per
    assert "No lumping factor was applied" in per
    assert "No minimum bout-support threshold" in per
    assert "exhaustive over candidate windows" in per
    assert "retained in the output as the Level-0" in per
    # zero means off, as in the engine
    z = methods_text(Config(max_edges=0, min_samples_frac=0, lumping_factor=0))
    assert "capped at 0" not in z and "at least 0%" not in z and "lumping factor of 0" not in z


def test_methods_text_reports_the_seed_only_with_a_calibration():
    obs = _toy_obs()
    res = calibrate(obs, Config(min_lag=1), null="rotation", B=5, seed=123)
    assert res.seed == 123
    with_cal = methods_text(Config(min_lag=1), observations=obs, calibration=res)
    assert "random seed 123" in with_cal and "NumPy" in with_cal
    assert "random seed" not in methods_text(Config(min_lag=1), observations=obs)


def test_compare_nulls_summary_names_the_fwer_criterion():
    obs = _toy_obs()
    cmp_ = compare_nulls(obs, Config(min_lag=1), nulls=("rotation", "shuffle"), B=5, method="fwer", alpha=0.01)
    assert "Holm alpha=0.01" in cmp_.summary()


# ---------------------------------------------------------------- data checks
def _read(tmp_path, text, **kw):
    f = tmp_path / "t.csv"
    f.write_text(text, encoding="utf-8")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            obs = read_table(f, **kw)
        except DataFormatError as e:
            return None, str(e)
    return obs, buf.getvalue()


def test_w15_is_silent_on_a_seconds_coded_match(tmp_path):
    text = "observation,event,start\n" + "\n".join(f"p1,{'ab'[i % 2]},{i * 600}" for i in range(10))
    _, out = _read(tmp_path, text, time_unit="s", report="all")
    assert "W15" not in out


def test_w15_reports_in_the_files_own_unit(tmp_path):
    text = "observation,event,start\np1,a,1\np1,b,2000000\np1,a,3\np1,b,4\np1,a,5\np1,b,6"
    _, out = _read(tmp_path, text, time_unit="s", report="all")
    assert "W15" in out and "2000000 s" in out


def test_i24_fires_on_exact_duplicate_rows(tmp_path):
    _, out = _read(tmp_path, "observation,event,start\np1,pass,0\np1,pass,0\np1,shot,3", report="all")
    assert "(I24)" in out


def test_inf_is_a_w10_not_a_crash(tmp_path):
    obs, out = _read(tmp_path, "observation,event,start\np1,shot,inf\np1,pass,0\np1,shot,3", report="all")
    assert obs is not None and "(W10)" in out and len(obs[0].events) == 2


def test_named_missing_window_column_is_reported_and_default_is_silent(tmp_path):
    text = "observation,event,start\np1,pass,0\np1,shot,3"
    obs, out = _read(tmp_path, text, obs_start="Possession Start", obs_end="Possession End")
    assert "(W16)" in out and obs[0].T == 3000      # default time_unit is seconds
    _, out2 = _read(tmp_path, text, report="all")
    assert "W16" not in out2


def test_pipe_separated_file_gets_the_separator_hint(tmp_path):
    obs, msg = _read(tmp_path, "observation|event|start\np1|pass|0\np1|shot|3")
    assert obs is None and "E02" in msg


# ---------------------------------------------------------------- outputs
def test_report_only_returns_paths_it_wrote(tmp_path):
    obs = _toy_obs()[:2]
    res = calibrate(obs, Config(min_lag=1, min_occurrence=50), null="rotation", B=2)
    written = report(res, str(tmp_path / "out"))
    for key, path in written.items():
        assert Path(path).exists(), key


@needs_data
def test_guided_path_labels_intervals_in_milliseconds(tmp_path):
    res = run_analysis(str(DATA), time_unit="ms", null="rotation", min_lag=1, B=5,
                       outdir=str(tmp_path / "out"))
    assert res.ci_unit == "ms"
    row = next(csv.DictReader(open(res.files["table"], encoding="utf-8")))
    assert row["critical_interval"].endswith("ms")
    # the window columns are read by default, as read_table does
    assert "1064634" in res.methods.replace(",", "")


def test_two_groups_template_runs(tmp_path):
    rows = []
    rnd = random.Random(1)
    for k in range(40):
        t = 0
        for _ in range(8):
            t += rnd.randint(100, 900); rows.append((f"o{k}", rnd.choice("ABCD"), t))
        if k % 2 == 0:
            rows.append((f"o{k}", "A", t + 100)); rows.append((f"o{k}", "B", t + 600))
    with open(tmp_path / "my_events.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["observation", "event", "start"]); w.writerows(rows)
    with open(tmp_path / "my_groups.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh); w.writerow(["observation", "group"])
        w.writerows((f"o{k}", "even" if k % 2 == 0 else "odd") for k in range(40))
    script = new_analysis(str(tmp_path / "cmp.py"), template="two_groups")
    r = subprocess.run([sys.executable, script], cwd=tmp_path, capture_output=True, text=True,
                       env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "group_contrast.png").exists() or "nothing to compare" in r.stdout


def test_quickstart_runs_from_a_foreign_directory(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "examples" / "quickstart.py")], cwd=tmp_path,
                       capture_output=True, text=True, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stderr


def test_kept_reads_a_result_saved_before_0118():
    obs = _toy_obs()
    res = calibrate(obs, Config(min_lag=1), null="rotation", B=5, seed=1)
    before = {method: [id(c) for c in res.kept(method)] for method in ("fdr", "by", "fwer")}
    # mimic an unpickled 0.1.17 object: only the undecorated decision fields present
    for c in res.real:
        for name in list(c.__dict__):
            if name.endswith(("_count", "_sigstrength")):
                del c.__dict__[name]
    after = {method: [id(c) for c in res.kept(method)] for method in ("fdr", "by", "fwer")}
    assert after == before
