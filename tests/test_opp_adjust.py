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


def test_season_schedule_ease(monkeypatch):
    """One player faces only stingy defenses, one only soft ones, and outside games count at face value."""
    from pipeline import factors, opp_adjust
    from pipeline.players import STATS
    n, games = 40, 30
    rng = np.random.default_rng(1)
    rows = [(i, (i + 1 + g % (n - 1)) % n) for g in range(games) for i in range(n)]
    a, b = np.array(rows).T
    bad = np.where(b < n // 2, -.06, .06)                       # opponents 0-19 defend well
    k = len(a)
    T = {s: np.full(k, 10.) for s in STATS}
    T.update(fga=np.full(k, 60.), tpa=np.full(k, 20.), fta=np.full(k, 20.), ftm=14 + rng.normal(0, 1, k), poss=np.full(k, 70.))
    T["fgm"] = 60 * (.45 + bad + rng.normal(0, .01, k)); T["tpm"] = np.full(k, 7.); T["pts"] = 2 * T["fgm"] + 21
    for z in ("rim_m", "rim_a", "jumper_m", "jumper_a"):
        T[z] = np.zeros(k)
    G = {"team": a, "opp": b, "venue": np.zeros(k), "min": np.full(k, 40.), "half": np.zeros(k, int), "free": 0}
    tough = np.where((a == 0) & (b < n // 2))[0]
    soft = np.where((a == 0) & (b >= n // 2))[0]
    tg = np.concatenate([tough, soft])
    P = {s: np.full(len(tg), 2.) for s in STATS}
    P.update(fga=np.full(len(tg), 10.), fgm=np.full(len(tg), 5.), pts=np.full(len(tg), 13.), min=np.full(len(tg), 30.),
             id=np.repeat([0, 1], [len(tough), len(soft)]), tg=tg)
    meta = {"keys": [(1, 0), (2, 0)], "pteam": np.array([0, 0]), "teams": list(range(n)), "guard": np.array([True, True])}
    monkeypatch.setattr(opp_adjust, "load", lambda *x, **k: (G, T, dict(T), P, meta))
    conn = type("C", (), {})()
    monkeypatch.setattr(factors, "team_games", lambda *x: [0] * 999)
    r = opp_adjust.season(conn, 2027, "d1")
    for s in ("ppg", "ortg", "ts", "efg"):
        assert r[(1, 0)][s] < .97 and r[(2, 0)][s] > 1.03, s
    G["free"] = n // 2                                          # the soft ones are now outside levels
    assert opp_adjust.season(conn, 2027, "d1")[(2, 0)]["ppg"] == 1


def test_no_variation_at_all_is_survivable():
    a, b = np.arange(40) % 20, (np.arange(40) + 7) % 20
    g = {"team": a, "opp": b, "venue": np.zeros(40)}
    mu, _, d, _ = effects(np.full(40, 5.), np.full(40, 10.), g, 20)
    assert abs(mu - .5) < 1e-6 and np.abs(d).max() < 1e-6
