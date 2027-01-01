"""Opponent effects behind the adjusted player stats test (pipeline/opp_adjust.py)."""
import numpy as np

from pipeline.opp_adjust import effects


def season(opp_sd, n=60, rounds=24, seed=3):
    rng = np.random.default_rng(seed)
    team, opp = rng.normal(0, .03, n), rng.normal(0, opp_sd, n)
    a, b, v = [], [], []
    for _ in range(rounds):
        p = rng.permutation(n)
        for i, j in zip(p[::2], p[1::2]):
            a += [i, j]; b += [j, i]; v += [1, -1]
    a, b, v = np.array(a), np.array(b), np.array(v, float)
    den = rng.integers(45, 65, len(a)).astype(float)
    num = rng.binomial(den.astype(int), np.clip(.5 + team[a] + opp[b] + .01 * v, 0, 1)).astype(float)
    return opp, effects(num, den, {"team": a, "opp": b, "venue": v}, n)


def test_recovers_real_opponent_effects():
    opp, (mu, home, d, diag) = season(.03)
    assert abs(mu - .5) < .02 and abs(home - .01) < .006
    assert np.corrcoef(opp, d)[0, 1] > .8
    assert .02 < diag["opp_sd"] < .04


def test_shrinks_away_effects_that_are_only_noise():
    _, (_, _, d, diag) = season(0)
    assert np.std(d) < .006
