"""calibrate(statistic=...) (0.1.18): the default must reproduce the pre-0.1.18
numbers exactly, the strength option must run on the same surrogates, and an
unknown statistic must raise. Expected values below were produced by 0.1.17
(before the option existed) on the same fixture."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest                                                    # noqa: E402
from tpattern import read_table, Config, calibrate               # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"

# signature -> (N, beats_count, p_emp_strength, fdr_q, fdr_q_by); B = 20, seed = 99,
# profile null, Config(min_lag=1), World Cup goals. p_emp = (1 + beats)/21.
PRE_0118_PROFILE = {
    "(Cross_Incomplete_NoPressure Challenge_Pressure)": (3, 1, 0.7736625514403292, 0.22857142857142856, 0.7093052978767264),
    "(Cross_Incomplete_NoPressure Shot_Goal_NoPressure)": (8, 2, 0.6049382716049383, 0.24489795918367346, 0.7599699620107783),
    "(Cross_Incomplete_NoPressure Shot_Goal_Pressure)": (14, 0, 0.48559670781893005, 0.22857142857142856, 0.7093052978767264),
    "(Cross_Incomplete_Pressure Shot_Goal_NoPressure)": (6, 0, 0.6296296296296297, 0.22857142857142856, 0.7093052978767264),
    "(Pass_Complete_Anticipation Pass_Complete_NoPressure)": (7, 1, 0.588477366255144, 0.22857142857142856, 0.7093052978767264),
    "(Pass_Complete_LooseBall Pass_Complete_NoPressure)": (3, 10, 0.6296296296296297, 0.6285714285714287, 1.0),
    "(Pass_Complete_NoPressure Challenge_Pressure)": (4, 2, 0.5432098765432098, 0.24489795918367346, 0.7599699620107783),
    "(Pass_Complete_NoPressure Pass_Complete_LooseBall)": (3, 9, 0.6337448559670782, 0.6285714285714287, 1.0),
    "(Pass_Complete_NoPressure Pass_Complete_Pressure)": (5, 19, 0.6831275720164609, 0.9523809523809522, 1.0),
    "(Pass_Complete_Pressure Challenge_Pressure)": (5, 4, 0.7037037037037037, 0.3571428571428571, 1.0),
    "(Pass_Complete_Pressure Pass_Complete_NoPressure)": (3, 19, 0.2139917695473251, 0.9523809523809522, 1.0),
    "(Pass_Complete_Pressure Shot_Goal_NoPressure)": (3, 1, 0.7489711934156379, 0.22857142857142856, 0.7093052978767264),
}
PRE_0118_ROTATION_BEATS = {  # signature -> beats under the rotation null, same settings
    "(Cross_Incomplete_NoPressure Challenge_Pressure)": 2,
    "(Cross_Incomplete_NoPressure Shot_Goal_NoPressure)": 0,
    "(Cross_Incomplete_NoPressure Shot_Goal_Pressure)": 0,
    "(Cross_Incomplete_Pressure Shot_Goal_NoPressure)": 0,
    "(Pass_Complete_Anticipation Pass_Complete_NoPressure)": 2,
    "(Pass_Complete_LooseBall Pass_Complete_NoPressure)": 10,
    "(Pass_Complete_NoPressure Challenge_Pressure)": 6,
    "(Pass_Complete_NoPressure Pass_Complete_LooseBall)": 10,
    "(Pass_Complete_NoPressure Pass_Complete_Pressure)": 7,
    "(Pass_Complete_Pressure Challenge_Pressure)": 4,
    "(Pass_Complete_Pressure Pass_Complete_NoPressure)": 15,
    "(Pass_Complete_Pressure Shot_Goal_NoPressure)": 3,
}


@pytest.fixture(scope="module")
def goals():
    return read_table(DATA / "worldcup_goals.csv", obs_start="obs_start",
                      obs_end="obs_end", time_unit="ms")


def test_default_identical_to_pre_0118(goals):
    for kw in ({}, {"statistic": "count"}):
        r = calibrate(goals, Config(min_lag=1), null="profile", B=20, seed=99, **kw)
        assert r.statistic == "count"
        got = {c.pattern.signature(): c for c in r.real}
        assert set(got) == set(PRE_0118_PROFILE)
        for sig, (N, beats, pstr, q, qby) in PRE_0118_PROFILE.items():
            c = got[sig]
            assert c.N == N
            assert c.p_emp == (1 + beats) / 21 == c.p_emp_count
            assert c.p_emp_strength == pstr
            assert c.fdr_q == q == c.fdr_q_count
            assert c.fdr_q_by == qby == c.fdr_q_by_count
            assert c.fwer_keep is False
        assert r.surrogate_counts[1] == [14, 9, 11, 8, 11, 10, 12, 11, 13, 12, 14, 17,
                                         12, 9, 10, 17, 18, 11, 11, 12]


def test_default_identical_rotation(goals):
    r = calibrate(goals, Config(min_lag=1), null="rotation", B=20, seed=99)
    got = {c.pattern.signature(): c.p_emp for c in r.real}
    assert got == {s: (1 + b) / 21 for s, b in PRE_0118_ROTATION_BEATS.items()}


def test_strength_option_runs_on_same_surrogates(goals):
    rc = calibrate(goals, Config(min_lag=1), null="profile", B=20, seed=99)
    rs = calibrate(goals, Config(min_lag=1), null="profile", B=20, seed=99,
                   statistic="strength")
    assert rs.statistic == "strength"
    cc = {c.pattern.signature(): c for c in rc.real}
    cs = {c.pattern.signature(): c for c in rs.real}
    assert set(cc) == set(cs)
    for sig in cc:
        a, b = cc[sig], cs[sig]
        # identical surrogates: both statistics agree across the two runs
        assert a.p_emp_count == b.p_emp_count
        assert a.p_emp_sigstrength == b.p_emp_sigstrength
        # the selected statistic fills the decision fields
        assert b.p_emp == b.p_emp_sigstrength and b.fdr_q == b.fdr_q_sigstrength
        assert b.fdr_q_by == b.fdr_q_by_sigstrength and b.fwer_keep == b.fwer_keep_sigstrength
        assert 1 / 21 <= b.p_emp_sigstrength <= 1.0
        assert b.fdr_q_by_sigstrength >= b.fdr_q_sigstrength
    assert {id(c) for c in rs.kept("fdr")} == {id(c) for c in rs.kept("fdr", statistic="strength")}
    assert [c.pattern.signature() for c in rs.kept("fdr", statistic="count")] == \
           [c.pattern.signature() for c in rc.kept("fdr")]


def test_unknown_statistic_raises(goals):
    with pytest.raises(ValueError, match="unknown statistic"):
        calibrate(goals, Config(min_lag=1), B=2, statistic="fixed")
    r = calibrate(goals, Config(min_lag=1), B=2)
    with pytest.raises(ValueError):
        r.kept("fdr", statistic="Count")


def test_methods_text_default_unchanged(goals):
    from tpattern.methods import methods_text
    r = calibrate(goals, Config(min_lag=1), B=2)
    t = methods_text(Config(min_lag=1), calibration=r)
    assert "selection over candidate intervals). Because the empirical" in t
    r2 = calibrate(goals, Config(min_lag=1), B=2, statistic="strength")
    assert "analytic strength" in methods_text(Config(min_lag=1), calibration=r2)
