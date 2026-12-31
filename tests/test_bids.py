import numpy as np

from pipeline import bids, db, season_sim


def _season(ineligible=()):
    """Eight four-team conferences; lower ids are better. Everyone has played a round robin."""
    conn = db.connect(":memory:")
    conf = {t: f"c{(t - 1) % 8}" for t in range(1, 33)}
    for t, c in conf.items():
        slug = "mercyhurst" if t in ineligible else f"t{t}"
        conn.execute("INSERT INTO teams (team_id, slug, name) VALUES (?,?,?)", (t, slug, f"T{t}"))
        conn.execute("INSERT INTO team_seasons (team_id, season_id, division, conf_id) VALUES (?,2027,'d1',?)", (t, c))
    gid = 0
    for h in range(1, 33):
        for a in range(h + 1, 33):
            gid += 1
            conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, neutral, status, home_score, "
                         "away_score, is_conference, source, source_game_id, updated_at) "
                         "VALUES (?,2027,'2026-12-01',?,?,1,'final',80,70,?,'x',?,'x')",
                         (gid, h, a, int(conf[h] == conf[a]), str(gid)))
    fit = {"teams": {t: {"adj_o": 100.0 + 16 - t, "adj_d": 100.0, "adj_t": 70.0} for t in conf},
           "mu": 100.0, "h": 1.5, "mu_t": 70.0, "sigma": 11.0}
    return conn, fit


def _run(monkeypatch, today="2027-01-01", **kw):
    monkeypatch.setitem(bids.FIELD, "d1", 14)
    monkeypatch.setitem(bids.BUBBLE_RANK, "d1", 14)
    conn, fit = _season(**kw)
    return season_sim.simulate(conn, 2027, "d1", fit, today, {}, np.random.default_rng(1), sims=2000, regions={})


def test_field_adds_up_and_follows_results(monkeypatch):
    out = {t: x["bid"] for t, x in _run(monkeypatch).items()}
    assert abs(sum(b["in"] for b in out.values()) - 14) < 0.01
    assert abs(sum(b["auto"] for b in out.values()) - 8) < 0.01
    assert out[1]["label"] == "lock" and out[32]["label"] == "mustwin"
    assert out[1]["in"] > out[14]["in"] > out[32]["in"]
    assert all(abs(b["in"] - b["auto"] - (1 - b["auto"]) * b["al"]) < 0.01 for b in out.values())


def test_ineligible_team_gets_no_bid(monkeypatch):
    out = {t: x["bid"] for t, x in _run(monkeypatch, ineligible=(1,)).items()}
    assert out[1] == {"label": "ineligible"}
    assert abs(sum(b.get("in", 0) for b in out.values()) - 13) < 1.01


def test_odds_stop_when_conference_tournaments_start(monkeypatch):
    assert all(x["bid"] is None for x in _run(monkeypatch, today="2027-03-14").values())
    assert bids.open_for("d1", "2027-03-13") and not bids.open_for("d1", "2027-03-14")
    assert bids.open_for("d3", "2027-02-28") and not bids.open_for("d3", "2027-03-01")   # real formats
    assert bids.open_for("d3", "2030-02-11") and not bids.open_for("d3", "2030-02-12")   # generic


def test_labels():
    assert [bids.label(p) for p in (1, .99, .95, .7, .5, .1, .05)] == \
        ["lock", "lock", "near", "solid", "bubble", "outside", "mustwin"]


def test_stakes_are_highest_on_the_bubble_and_zero_when_nothing_can_change(monkeypatch):
    monkeypatch.setitem(bids.FIELD, "d1", 14)
    monkeypatch.setitem(bids.BUBBLE_RANK, "d1", 14)
    conn, fit = _season()
    for gid, h, a in ((9001, 13, 14), (9002, 31, 32), (9003, 1, 32)):
        conn.execute("INSERT INTO games (game_id, season_id, date, home_id, away_id, neutral, status, is_conference, source, "
                     "source_game_id, updated_at) VALUES (?,2027,'2027-01-05',?,?,1,'scheduled',0,'x',?,'x')", (gid, h, a, str(gid)))
    out = {}
    season_sim.simulate(conn, 2027, "d1", fit, "2027-01-01", {}, np.random.default_rng(1), sims=4000, regions={},
                        horizon={9001, 9002, 9003}, stakes=out)
    assert set(out) == {9001, 9002, 9003}
    assert max(out[9001]["bid"])[0] > 0.08 and max(out[9002]["bid"])[0] < 0.04 and max(out[9003]["bid"])[0] < 0.04


def test_swing_ignores_noise():
    rng = np.random.default_rng(3)
    good, won = rng.random(4000) < 0.5, rng.random(4000) < 0.5
    assert bids.swing(good, won)[0] < 0.02
    assert abs(bids.swing(won | good, won)[0] - 0.5) < 0.05
    assert bids.swing(good, np.ones(4000, bool))[0] == 0
    d, p, q = bids.swing(won | good, won)
    assert p == 1 and abs(q - 0.5) < 0.05


def test_swing_leaves_out_what_a_win_says_about_the_team():
    rng = np.random.default_rng(5)
    form = rng.normal(0, 1, 40000)                          # how good the team turns out to be
    chance = bids.cdf(form)
    won = rng.random(40000) < chance
    late = form + rng.normal(0, 1, 40000)
    assert bids.swing(late > 0, won)[0] > 0.3               # the game doesn't matter, but winners are better teams
    assert bids.swing(late > 0, won, chance)[0] < 0.03
    assert abs(bids.swing(late + won > 0.5, won, chance)[0] - 0.27) < 0.04      # and here a win is worth one point
