import numpy as np

from pipeline import db, season_sim


def _setup():
    conn = db.connect(":memory:")
    for t in range(1, 6):
        conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, f"t{t}", f"T{t}"))
        conn.execute("INSERT INTO team_seasons (team_id, season_id, division, conf_id) VALUES (?,2027,'d1','c')", (t,))
    gid = 0

    def add(h, a, status, date="2027-01-10", hs=None, as_=None):
        nonlocal gid
        gid += 1
        conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, status, home_score, "
                     "away_score, is_conference, source, source_game_id, updated_at) "
                     "VALUES (?,2027,?,?,?,?,?,?,1,'x',?,'x')", (gid, date, h, a, status, hs, as_, str(gid)))
    add(1, 2, "final", "2026-12-01", 80, 70)
    add(3, 4, "final", "2026-12-01", 60, 70)
    add(1, 3, "scheduled", "2026-12-02")       # never reported: not a remaining game
    add(1, 5, "postponed")
    for h, a in ((1, 3), (1, 4), (2, 3), (2, 4), (5, 1), (5, 2)):
        add(h, a, "scheduled")
    fit = {"teams": {t: {"adj_o": 100.0 + 3 * (3 - t), "adj_d": 100.0, "adj_t": 70.0} for t in range(1, 6)},
           "mu": 100.0, "h": 1.5, "mu_t": 70.0, "sigma": 11.0}
    return conn, fit


def test_projection_adds_up():
    conn, fit = _setup()
    out = season_sim.simulate(conn, 2027, "d1", fit, "2027-01-01", {}, np.random.default_rng(1))
    assert out[1]["games"] == 4 and out[1]["left"] == 3
    for x in out.values():
        assert abs(x["proj_w"] + x["proj_l"] - x["games"]) < 0.11
        assert x["lo"] <= x["proj_w"] + 0.5 and x["hi"] >= x["proj_w"] - 0.5
    assert abs(sum(x["proj_w"] for x in out.values()) - 8) < 0.2      # one win per game
    assert abs(sum(x["title"] for x in out.values()) - 1) < 0.002
    assert abs(sum(x["top4"] for x in out.values()) - 4) < 0.002


def test_strength_offsets_keep_single_game_odds():
    conn, fit = _setup()
    conn.execute("DELETE FROM games WHERE status='scheduled' AND NOT (home_id=1 AND away_id=3)")
    p = season_sim.predict(fit, 1, 3, False, True)["home_win_prob"]
    out = season_sim.simulate(conn, 2027, "d1", fit, "2027-01-01", {}, np.random.default_rng(2), sims=100_000)
    won = dict(out[1]["dist"])[2]
    assert abs(won - p) < 0.01
